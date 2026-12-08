import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.models.enums import NarrativeScope
from app.schemas.entity_resolution import CharacterIdentity
from app.schemas.extraction import ChapterExtraction, ExtractedCharacter
from app.services.llm import (
    LLMConfigurationError,
    LLMIncompleteResponseError,
    LLMRefusalError,
    LLMRequestError,
    LLMService,
    LLMValidationError,
    OpenAICompatibleClient,
    StructuredOutputMode,
)
from tests.test_extraction import valid_extraction_data


def completion_response(
    request: httpx.Request,
    content: str | None,
    *,
    finish_reason: str = "stop",
    refusal: str | None = None,
    usage: dict[str, int] | None = None,
) -> httpx.Response:
    payload: dict[str, Any] = {
        "id": "chatcmpl-test",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": content,
                    "refusal": refusal,
                },
                "finish_reason": finish_reason,
            }
        ],
    }
    if usage is not None:
        payload["usage"] = usage
    return httpx.Response(200, request=request, json=payload)


def make_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    max_retries: int = 0,
    structured_output_mode: StructuredOutputMode = "json_schema",
) -> tuple[OpenAICompatibleClient, httpx.AsyncClient]:
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client = OpenAICompatibleClient(
        base_url="https://llm.example/v1",
        api_key="test-key",
        model="test-model",
        timeout_seconds=1,
        max_retries=max_retries,
        retry_base_delay=0,
        structured_output_mode=structured_output_mode,
        http_client=http_client,
    )
    return client, http_client


@pytest.mark.asyncio
async def test_service_extracts_one_chapter_with_strict_schema() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return completion_response(request, json.dumps(valid_extraction_data(), ensure_ascii=False))

    client, http_client = make_client(handler)
    try:
        extraction = await LLMService(client).extract_chapter(
            chapter_number=1,
            chapter_title="甄士隐梦幻识通灵",
            raw_text="忽见那厢来了一僧一道，且行且谈。故士隐常与他交接。",
        )
    finally:
        await http_client.aclose()

    assert isinstance(extraction, ChapterExtraction)
    assert extraction.characters[0].name == "甄士隐"
    assert len(requests) == 1
    request = requests[0]
    payload: dict[str, Any] = json.loads(request.content)
    assert request.url.path == "/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer test-key"
    assert payload["model"] == "test-model"
    assert payload["response_format"]["type"] == "json_schema"
    assert payload["response_format"]["json_schema"]["strict"] is True
    assert payload["response_format"]["json_schema"]["schema"]["additionalProperties"] is False
    assert "symbolism" in payload["messages"][0]["content"]
    assert "女读者" not in payload["messages"][0]["content"]
    assert "male reader" not in payload["messages"][0]["content"]
    assert "忽见那厢来了一僧一道" in payload["messages"][1]["content"]


@pytest.mark.asyncio
async def test_invalid_structured_output_is_retried_then_succeeds() -> None:
    calls = 0
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        requests.append(request)
        payload = valid_extraction_data()
        if calls == 1:
            payload["events"][0]["importance"] = 9
        return completion_response(request, json.dumps(payload, ensure_ascii=False))

    client, http_client = make_client(handler, max_retries=1)
    try:
        result = await client.create_structured_completion(
            messages=[{"role": "user", "content": "extract"}],
            response_model=ChapterExtraction,
            schema_name="chapter_extraction",
        )
    finally:
        await http_client.aclose()

    assert result.events[0].importance == 4
    assert calls == 2
    retry_payload = json.loads(requests[1].content)
    assert "failed validation" in retry_payload["messages"][-1]["content"]
    assert "events.0.importance" in retry_payload["messages"][-1]["content"]


@pytest.mark.asyncio
async def test_hallucinated_evidence_is_retried_then_succeeds() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        payload = valid_extraction_data()
        if calls == 1:
            payload["events"][0]["evidence"] = "原文中不存在的句子。"
        return completion_response(request, json.dumps(payload, ensure_ascii=False))

    client, http_client = make_client(handler, max_retries=1)
    try:
        result = await LLMService(client).extract_chapter(
            chapter_number=1,
            chapter_title="甄士隐梦幻识通灵",
            raw_text="忽见那厢来了一僧一道，且行且谈。故士隐常与他交接。",
        )
    finally:
        await http_client.aclose()

    assert result.events[0].evidence in "忽见那厢来了一僧一道，且行且谈。"
    assert calls == 2


@pytest.mark.asyncio
async def test_unverifiable_optional_relationship_evidence_is_cleared() -> None:
    calls = 0
    source = valid_extraction_data()["events"][0]["evidence"]

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        payload = valid_extraction_data()
        payload["relationships"][0]["evidence"] = "not an exact source quote"
        return completion_response(request, json.dumps(payload, ensure_ascii=False))

    client, http_client = make_client(handler, max_retries=1)
    try:
        result = await LLMService(client).extract_chapter(
            chapter_number=1,
            chapter_title="Chapter One",
            raw_text=source,
        )
    finally:
        await http_client.aclose()

    assert result.relationships[0].evidence is None
    assert calls == 1


@pytest.mark.asyncio
async def test_invalid_json_exhausts_retries() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return completion_response(request, "not-json")

    client, http_client = make_client(handler, max_retries=1)
    try:
        with pytest.raises(LLMValidationError):
            await client.create_structured_completion(
                messages=[{"role": "user", "content": "extract"}],
                response_model=ChapterExtraction,
                schema_name="chapter_extraction",
            )
    finally:
        await http_client.aclose()

    assert calls == 2


@pytest.mark.asyncio
async def test_timeout_is_retried() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("simulated timeout", request=request)
        return completion_response(request, json.dumps(valid_extraction_data(), ensure_ascii=False))

    client, http_client = make_client(handler, max_retries=1)
    try:
        result = await client.create_structured_completion(
            messages=[{"role": "user", "content": "extract"}],
            response_model=ChapterExtraction,
            schema_name="chapter_extraction",
        )
    finally:
        await http_client.aclose()

    assert result.summary
    assert calls == 2


@pytest.mark.asyncio
async def test_rate_limit_is_retried_but_bad_request_is_not() -> None:
    rate_limit_calls = 0

    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        nonlocal rate_limit_calls
        rate_limit_calls += 1
        if rate_limit_calls == 1:
            return httpx.Response(429, request=request, json={"error": "rate limited"})
        return completion_response(request, json.dumps(valid_extraction_data(), ensure_ascii=False))

    retry_client, retry_http_client = make_client(rate_limit_handler, max_retries=1)
    try:
        await retry_client.create_structured_completion(
            messages=[{"role": "user", "content": "extract"}],
            response_model=ChapterExtraction,
            schema_name="chapter_extraction",
        )
    finally:
        await retry_http_client.aclose()
    assert rate_limit_calls == 2

    bad_request_calls = 0

    def bad_request_handler(request: httpx.Request) -> httpx.Response:
        nonlocal bad_request_calls
        bad_request_calls += 1
        return httpx.Response(400, request=request, json={"error": "bad request"})

    fail_client, fail_http_client = make_client(bad_request_handler, max_retries=2)
    try:
        with pytest.raises(LLMRequestError) as error:
            await fail_client.create_structured_completion(
                messages=[{"role": "user", "content": "extract"}],
                response_model=ChapterExtraction,
                schema_name="chapter_extraction",
            )
    finally:
        await fail_http_client.aclose()

    assert error.value.status_code == 400
    assert bad_request_calls == 1


@pytest.mark.asyncio
async def test_refusal_and_incomplete_response_are_explicit() -> None:
    def refusal_handler(request: httpx.Request) -> httpx.Response:
        return completion_response(request, None, refusal="I cannot process this request.")

    refusal_client, refusal_http_client = make_client(refusal_handler, max_retries=2)
    try:
        with pytest.raises(LLMRefusalError):
            await refusal_client.create_structured_completion(
                messages=[{"role": "user", "content": "extract"}],
                response_model=ChapterExtraction,
                schema_name="chapter_extraction",
            )
    finally:
        await refusal_http_client.aclose()

    def incomplete_handler(request: httpx.Request) -> httpx.Response:
        return completion_response(request, "{}", finish_reason="length")

    incomplete_client, incomplete_http_client = make_client(incomplete_handler)
    try:
        with pytest.raises(LLMIncompleteResponseError):
            await incomplete_client.create_structured_completion(
                messages=[{"role": "user", "content": "extract"}],
                response_model=ChapterExtraction,
                schema_name="chapter_extraction",
            )
    finally:
        await incomplete_http_client.aclose()


@pytest.mark.asyncio
async def test_json_object_compatibility_mode_still_validates_locally() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return completion_response(request, json.dumps(valid_extraction_data(), ensure_ascii=False))

    client, http_client = make_client(handler, structured_output_mode="json_object")
    try:
        await client.create_structured_completion(
            messages=[{"role": "user", "content": "extract JSON"}],
            response_model=ChapterExtraction,
            schema_name="chapter_extraction",
        )
    finally:
        await http_client.aclose()

    payload = json.loads(requests[0].content)
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["temperature"] == 0
    assert payload["max_tokens"] == 8192
    schema_prompt = payload["messages"][0]["content"]
    assert "JSON OUTPUT CONTRACT" in schema_prompt
    assert '"additionalProperties":false' in schema_prompt
    assert '"characters"' in schema_prompt
    assert '"source"' in schema_prompt
    assert '"character1"' not in schema_prompt


def test_client_rejects_missing_model_and_unsafe_schema_name() -> None:
    with pytest.raises(LLMConfigurationError, match="model"):
        OpenAICompatibleClient(
            base_url="https://llm.example/v1",
            api_key="",
            model="",
        )

    with pytest.raises(LLMConfigurationError, match="max_output_tokens"):
        OpenAICompatibleClient(
            base_url="https://llm.example/v1",
            api_key="",
            model="test-model",
            max_output_tokens=128,
        )


@pytest.mark.asyncio
async def test_character_resolution_retries_candidate_id_outside_shortlist() -> None:
    calls = 0
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        requests.append(request)
        character_id = 999 if calls == 1 else 1
        content = json.dumps(
            {
                "action": "merge",
                "character_id": character_id,
                "confidence": 0.96,
                "reason": "The title and aliases identify the same person.",
            }
        )
        return completion_response(request, content)

    client, http_client = make_client(handler, max_retries=1)
    try:
        decision = await LLMService(client).resolve_character(
            extracted=ExtractedCharacter(
                name="Colonel Aureliano",
                aliases=[],
                description=None,
                narrative_scope=NarrativeScope.FRAME,
                narrative_work=None,
            ),
            candidates=[
                CharacterIdentity(
                    id=1,
                    canonical_name="Aureliano Buendía",
                    aliases=["Colonel Aureliano Buendía"],
                    description=None,
                    narrative_scope=NarrativeScope.FRAME,
                    narrative_work=None,
                )
            ],
        )
    finally:
        await http_client.aclose()

    assert decision.character_id == 1
    assert calls == 2
    payload = json.loads(requests[0].content)
    assert payload["response_format"]["json_schema"]["name"] == "character_resolution"
    assert "Aureliano Buendía" in payload["messages"][1]["content"]
    assert "male reader" not in payload["messages"][0]["content"]


@pytest.mark.asyncio
async def test_usage_from_retries_is_summed() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        payload = valid_extraction_data()
        usage = {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}
        if calls == 1:
            payload["events"][0]["importance"] = 9
            usage = {"input_tokens": 8, "output_tokens": 2, "total_tokens": 10}
        return completion_response(
            request, json.dumps(payload, ensure_ascii=False), usage=usage
        )

    client, http_client = make_client(handler, max_retries=1)
    try:
        await client.create_structured_completion(
            messages=[{"role": "user", "content": "extract"}],
            response_model=ChapterExtraction,
            schema_name="chapter_extraction",
        )
        usage = client.take_usage()
    finally:
        await http_client.aclose()

    assert usage.input_tokens == 18
    assert usage.output_tokens == 6
    assert usage.total_tokens == 24
    assert usage.call_count == 2
    assert client.take_usage().call_count == 0
