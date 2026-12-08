import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any, Literal, Self, TypeVar

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from app.core.config import Settings, settings
from app.schemas.entity_resolution import (
    CharacterIdentity,
    CharacterResolutionBatch,
    CharacterResolutionDecision,
)
from app.schemas.extraction import ChapterExtraction, ExtractedCharacter
from app.schemas.synthesis import BookSynthesis
from app.schemas.usage import LLMUsage, usage_from_response_body
from app.services.entity_resolution_prompt import (
    build_character_resolution_batch_messages,
    build_character_resolution_messages,
    validate_character_resolution_batch,
    validate_character_resolution_decision,
)
from app.services.extraction import (
    align_equivalent_evidence_to_source,
    build_chapter_extraction_messages,
    clear_unverifiable_relationship_evidence,
    qualify_embedded_narrators,
    validate_extraction_evidence,
)
from app.services.narrative_profile import NarrativeProfile, narrative_profile_from_settings
from app.services.synthesis import build_book_synthesis_messages

logger = logging.getLogger(__name__)

StructuredOutputMode = Literal["json_schema", "json_object"]
ReasoningEffort = Literal["none", "minimal", "low", "medium", "high"]
ThinkingType = Literal["enabled", "disabled"]
SleepCallable = Callable[[float], Awaitable[None]]
ModelT = TypeVar("ModelT", bound=BaseModel)
_SCHEMA_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_RETRYABLE_STATUS_CODES = {408, 409, 425, 429}


class LLMError(RuntimeError):
    retryable = False


class LLMConfigurationError(LLMError):
    pass


class LLMRequestError(LLMError):
    def __init__(self, message: str, *, retryable: bool, status_code: int | None = None) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


class LLMTimeoutError(LLMRequestError):
    def __init__(self) -> None:
        super().__init__("LLM request timed out", retryable=True)


class LLMResponseError(LLMError):
    retryable = True


class LLMValidationError(LLMResponseError):
    pass


class LLMIncompleteResponseError(LLMResponseError):
    pass


class LLMRefusalError(LLMResponseError):
    retryable = False


class _CompletionMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: str | None = None
    refusal: str | None = None


class _CompletionChoice(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: _CompletionMessage
    finish_reason: str | None = None


class _CompletionEnvelope(BaseModel):
    model_config = ConfigDict(extra="ignore")

    choices: list[_CompletionChoice]


class OpenAICompatibleClient:
    """Small provider-neutral client for the Chat Completions compatible boundary."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 60.0,
        max_output_tokens: int = 8_192,
        max_retries: int = 2,
        retry_base_delay: float = 0.5,
        structured_output_mode: StructuredOutputMode = "json_schema",
        reasoning_effort: ReasoningEffort | None = None,
        thinking_type: ThinkingType | None = None,
        http_client: httpx.AsyncClient | None = None,
        sleep: SleepCallable = asyncio.sleep,
    ) -> None:
        clean_base_url = base_url.strip().rstrip("/")
        clean_model = model.strip()
        if not clean_base_url:
            raise LLMConfigurationError("LLM base URL is required")
        try:
            parsed_url = httpx.URL(clean_base_url)
        except httpx.InvalidURL as exc:
            raise LLMConfigurationError("LLM base URL is invalid") from exc
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.host:
            raise LLMConfigurationError("LLM base URL must be an absolute HTTP(S) URL")
        if not clean_model:
            raise LLMConfigurationError("LLM model is required")
        if timeout_seconds <= 0:
            raise LLMConfigurationError("LLM timeout must be positive")
        if max_output_tokens < 256:
            raise LLMConfigurationError("LLM max_output_tokens must be at least 256")
        if max_retries < 0:
            raise LLMConfigurationError("LLM max_retries cannot be negative")
        if retry_base_delay < 0:
            raise LLMConfigurationError("LLM retry_base_delay cannot be negative")
        if structured_output_mode not in {"json_schema", "json_object"}:
            raise LLMConfigurationError("Unsupported structured output mode")
        if reasoning_effort not in {None, "none", "minimal", "low", "medium", "high"}:
            raise LLMConfigurationError("Unsupported reasoning effort")
        if thinking_type not in {None, "enabled", "disabled"}:
            raise LLMConfigurationError("Unsupported thinking type")

        self._endpoint = f"{clean_base_url}/chat/completions"
        self._model = clean_model
        self._timeout = httpx.Timeout(timeout_seconds)
        self._max_output_tokens = max_output_tokens
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._structured_output_mode = structured_output_mode
        self._reasoning_effort = reasoning_effort
        self._thinking_type = thinking_type
        self._sleep = sleep
        self._headers = {"Accept": "application/json"}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"
        self._owns_http_client = http_client is None
        self._http_client = http_client or httpx.AsyncClient()
        self._pending_usage = LLMUsage()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_http_client:
            await self._http_client.aclose()

    def take_usage(self) -> LLMUsage:
        usage = self._pending_usage
        self._pending_usage = LLMUsage()
        return usage

    async def create_structured_completion(
        self,
        *,
        messages: Sequence[Mapping[str, str]],
        response_model: type[ModelT],
        schema_name: str,
        semantic_validator: Callable[[ModelT], None] | None = None,
    ) -> ModelT:
        if not messages:
            raise LLMConfigurationError("At least one LLM message is required")
        if _SCHEMA_NAME.fullmatch(schema_name) is None:
            raise LLMConfigurationError("Schema name must contain 1-64 safe characters")

        payload = self._build_payload(
            messages=messages, response_model=response_model, schema_name=schema_name
        )
        for attempt in range(1, self._max_retries + 2):
            try:
                result = await self._request_once(payload, response_model)
                if semantic_validator is not None:
                    try:
                        semantic_validator(result)
                    except ValueError as exc:
                        raise LLMValidationError(
                            f"LLM output failed semantic validation: {exc}"
                        ) from exc
                return result
            except LLMError as exc:
                if not exc.retryable or attempt > self._max_retries:
                    raise
                if isinstance(exc, LLMValidationError):
                    payload = self._add_validation_retry_guidance(payload, str(exc))
                delay = min(self._retry_base_delay * (2 ** (attempt - 1)), 8.0)
                logger.warning(
                    "LLM request retrying attempt=%d max_attempts=%d reason=%s",
                    attempt,
                    self._max_retries + 1,
                    type(exc).__name__,
                )
                await self._sleep(delay)

        raise AssertionError("retry loop exited unexpectedly")

    def _build_payload(
        self,
        *,
        messages: Sequence[Mapping[str, str]],
        response_model: type[BaseModel],
        schema_name: str,
    ) -> dict[str, Any]:
        if self._structured_output_mode == "json_schema":
            response_format: dict[str, Any] = {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": response_model.model_json_schema(mode="validation"),
                },
            }
            payload_messages = [dict(message) for message in messages]
        else:
            response_format = {"type": "json_object"}
            payload_messages = self._add_schema_prompt(messages, response_model)

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": payload_messages,
            "response_format": response_format,
            "temperature": 0,
            "max_tokens": self._max_output_tokens,
        }
        if self._reasoning_effort is not None:
            payload["reasoning"] = {
                "effort": self._reasoning_effort,
                "exclude": True,
            }
        if self._thinking_type is not None:
            payload["thinking"] = {"type": self._thinking_type}
        return payload

    @staticmethod
    def _add_schema_prompt(
        messages: Sequence[Mapping[str, str]], response_model: type[BaseModel]
    ) -> list[dict[str, str]]:
        schema = json.dumps(
            response_model.model_json_schema(mode="validation"),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        schema_instruction = (
            "JSON OUTPUT CONTRACT: Return exactly one JSON object matching the schema below. "
            "Use every required field, do not add fields, and preserve the stated value types.\n"
            f"{schema}"
        )
        payload_messages = [dict(message) for message in messages]
        for message in payload_messages:
            if message.get("role") == "system":
                message["content"] = f"{message['content'].rstrip()}\n\n{schema_instruction}"
                break
        else:
            payload_messages.insert(0, {"role": "system", "content": schema_instruction})
        return payload_messages

    @staticmethod
    def _add_validation_retry_guidance(
        payload: dict[str, Any], validation_error: str
    ) -> dict[str, Any]:
        retry_payload = dict(payload)
        retry_messages = [dict(message) for message in payload["messages"]]
        retry_messages.append(
            {
                "role": "system",
                "content": (
                    "The previous response failed validation. Return a fresh complete JSON object "
                    "that follows the output contract exactly. Validation feedback: "
                    f"{validation_error[:1_500]}"
                ),
            }
        )
        retry_payload["messages"] = retry_messages
        return retry_payload

    async def _request_once(self, payload: dict[str, Any], response_model: type[ModelT]) -> ModelT:
        try:
            response = await self._http_client.post(
                self._endpoint,
                headers=self._headers,
                json=payload,
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError from exc
        except httpx.TransportError as exc:
            raise LLMRequestError("LLM transport request failed", retryable=True) from exc

        if response.is_error:
            status_code = response.status_code
            retryable = status_code in _RETRYABLE_STATUS_CODES or status_code >= 500
            raise LLMRequestError(
                f"LLM request failed with HTTP {status_code}",
                retryable=retryable,
                status_code=status_code,
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise LLMResponseError("LLM returned an invalid response envelope") from exc
        self._pending_usage = self._pending_usage.add(usage_from_response_body(body))
        try:
            envelope = _CompletionEnvelope.model_validate(body)
        except ValidationError as exc:
            raise LLMResponseError("LLM returned an invalid response envelope") from exc
        if not envelope.choices:
            raise LLMResponseError("LLM response contained no choices")

        choice = envelope.choices[0]
        if choice.finish_reason not in {None, "stop"}:
            raise LLMIncompleteResponseError(f"LLM response was incomplete: {choice.finish_reason}")
        refusal = choice.message.refusal
        if refusal:
            raise LLMRefusalError("LLM refused the chapter extraction request")
        content = choice.message.content
        if not content or not content.strip():
            raise LLMResponseError("LLM response contained no structured content")

        try:
            return response_model.model_validate_json(content)
        except ValidationError as exc:
            details = self._format_validation_errors(exc)
            raise LLMValidationError(f"LLM output failed structured validation: {details}") from exc

    @staticmethod
    def _format_validation_errors(exc: ValidationError) -> str:
        issues: list[str] = []
        for error in exc.errors(include_input=False, include_url=False)[:12]:
            location = ".".join(str(part) for part in error["loc"]) or "root"
            issues.append(f"{location}: {error['msg']}")
        remaining = exc.error_count() - len(issues)
        if remaining > 0:
            issues.append(f"and {remaining} more validation errors")
        return "; ".join(issues)


class LLMService:
    def __init__(
        self,
        client: OpenAICompatibleClient,
        *,
        narrative_profile: NarrativeProfile | None = None,
    ) -> None:
        self._client = client
        self._narrative_profile = narrative_profile or NarrativeProfile()

    @classmethod
    def from_settings(cls, application_settings: Settings | None = None) -> Self:
        config = application_settings or settings
        client = OpenAICompatibleClient(
            base_url=config.llm_base_url,
            api_key=config.llm_api_key.get_secret_value(),
            model=config.llm_model,
            timeout_seconds=config.llm_timeout_seconds,
            max_output_tokens=config.llm_max_output_tokens,
            max_retries=config.llm_max_retries,
            retry_base_delay=config.llm_retry_base_delay,
            structured_output_mode=config.llm_structured_output_mode,
            reasoning_effort=config.llm_reasoning_effort,
            thinking_type=config.llm_thinking_type,
        )
        return cls(
            client,
            narrative_profile=narrative_profile_from_settings(config.narrative_separated_roles),
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    def take_usage(self) -> LLMUsage:
        return self._client.take_usage()

    async def extract_chapter(
        self,
        *,
        chapter_number: int,
        chapter_title: str,
        raw_text: str,
        known_characters: Sequence[CharacterIdentity] = (),
        previous_summaries: Sequence[str] = (),
    ) -> ChapterExtraction:
        logger.info("chapter extraction started chapter_number=%d", chapter_number)
        messages = build_chapter_extraction_messages(
            chapter_number=chapter_number,
            chapter_title=chapter_title,
            raw_text=raw_text,
            known_characters=[
                {
                    "canonical_name": character.canonical_name,
                    "aliases": character.aliases,
                    "description": character.description,
                    "narrative_scope": character.narrative_scope.value,
                    "narrative_work": character.narrative_work,
                }
                for character in known_characters[-120:]
            ],
            previous_summaries=list(previous_summaries[-3:]),
            narrative_profile=self._narrative_profile,
        )
        extraction = await self._client.create_structured_completion(
            messages=messages,
            response_model=ChapterExtraction,
            schema_name="chapter_extraction",
            semantic_validator=lambda result: self._validate_and_normalize_extraction(
                result, raw_text
            ),
        )
        logger.info(
            "chapter extraction completed chapter_number=%d "
            "characters=%d events=%d relationships=%d",
            chapter_number,
            len(extraction.characters),
            len(extraction.events),
            len(extraction.relationships),
        )
        return extraction

    async def synthesize_book(
        self, *, title: str, chapter_data: Sequence[dict[str, object]]
    ) -> BookSynthesis:
        logger.info("book synthesis started chapters=%d", len(chapter_data))
        result = await self._client.create_structured_completion(
            messages=build_book_synthesis_messages(title=title, chapter_data=chapter_data),
            response_model=BookSynthesis,
            schema_name="book_synthesis",
        )
        logger.info("book synthesis completed embedded_works=%d", len(result.embedded_works))
        return result

    @staticmethod
    def _validate_and_normalize_extraction(extraction: ChapterExtraction, raw_text: str) -> None:
        qualified = qualify_embedded_narrators(extraction)
        if qualified:
            logger.info("embedded narrators qualified count=%d", qualified)
        aligned = align_equivalent_evidence_to_source(extraction, raw_text)
        if aligned:
            logger.info("punctuation-equivalent evidence aligned count=%d", aligned)
        cleared = clear_unverifiable_relationship_evidence(extraction, raw_text)
        if cleared:
            logger.warning("unverifiable optional relationship evidence cleared count=%d", cleared)
        validate_extraction_evidence(extraction, raw_text)

    async def resolve_character(
        self,
        *,
        extracted: ExtractedCharacter,
        candidates: Sequence[CharacterIdentity],
    ) -> CharacterResolutionDecision:
        logger.info("character resolution started candidates=%d", len(candidates))
        messages = build_character_resolution_messages(
            extracted, candidates, narrative_profile=self._narrative_profile
        )
        decision = await self._client.create_structured_completion(
            messages=messages,
            response_model=CharacterResolutionDecision,
            schema_name="character_resolution",
            semantic_validator=lambda result: validate_character_resolution_decision(
                result, candidates
            ),
        )
        logger.info(
            "character resolution completed action=%s confidence=%.2f",
            decision.action,
            decision.confidence,
        )
        return decision

    async def resolve_characters(
        self,
        *,
        items: Sequence[tuple[ExtractedCharacter, Sequence[CharacterIdentity]]],
    ) -> list[CharacterResolutionDecision]:
        logger.info("character resolution batch started items=%d", len(items))
        batch = await self._client.create_structured_completion(
            messages=build_character_resolution_batch_messages(
                items, narrative_profile=self._narrative_profile
            ),
            response_model=CharacterResolutionBatch,
            schema_name="character_resolution_batch",
            semantic_validator=lambda result: validate_character_resolution_batch(result, items),
        )
        ordered = sorted(batch.decisions, key=lambda decision: decision.index)
        logger.info("character resolution batch completed items=%d", len(ordered))
        return [
            CharacterResolutionDecision(
                action=decision.action,
                character_id=decision.character_id,
                confidence=decision.confidence,
                reason=decision.reason,
            )
            for decision in ordered
        ]
