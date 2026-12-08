import logging
import unicodedata
from collections.abc import Sequence
from difflib import SequenceMatcher
from typing import Protocol

from app.schemas.entity_resolution import (
    CharacterIdentity,
    CharacterResolutionDecision,
    EntityResolutionResult,
    ResolutionMethod,
)
from app.schemas.extraction import ExtractedCharacter

logger = logging.getLogger(__name__)

_HONORIFICS = {
    "capt",
    "captain",
    "col",
    "colonel",
    "dame",
    "doctor",
    "don",
    "dona",
    "dr",
    "gen",
    "general",
    "lady",
    "lord",
    "miss",
    "mr",
    "mrs",
    "ms",
    "prof",
    "professor",
    "sir",
}
_GENERIC_CHINESE_NAMES = {
    "夫人",
    "公子",
    "先生",
    "太太",
    "姑娘",
    "小姐",
    "奶奶",
    "大爷",
    "二爷",
    "老爷",
}
_HIGH_CONFIDENCE = 0.9
_PLAUSIBLE_CONFIDENCE = 0.68
_MAX_LLM_CANDIDATES = 5


class CharacterResolutionProvider(Protocol):
    async def resolve_character(
        self,
        *,
        extracted: ExtractedCharacter,
        candidates: Sequence[CharacterIdentity],
    ) -> CharacterResolutionDecision: ...


class EntityResolutionService:
    def __init__(
        self,
        llm_service: CharacterResolutionProvider | None = None,
        *,
        llm_merge_threshold: float = 0.85,
    ) -> None:
        if not 0 <= llm_merge_threshold <= 1:
            raise ValueError("llm_merge_threshold must be between 0 and 1")
        self._llm_service = llm_service
        self._llm_merge_threshold = llm_merge_threshold

    async def resolve(
        self,
        extracted: ExtractedCharacter,
        existing_characters: Sequence[CharacterIdentity],
    ) -> EntityResolutionResult:
        incoming_names = _unique_names([extracted.name, *extracted.aliases])
        existing_characters = [
            character
            for character in existing_characters
            if character.narrative_scope is extracted.narrative_scope
            and (character.narrative_work or "") == (extracted.narrative_work or "")
            and not _generic_role_conflict(incoming_names, character)
        ]
        if not existing_characters:
            return _create_result(extracted, method="new", confidence=1.0, reason="no candidates")

        direct_matches = _direct_matches(incoming_names, existing_characters)
        if len(direct_matches) == 1:
            character, method = direct_matches[0]
            logger.info("entity matched character_id=%d method=%s", character.id, method)
            return _merge_result(extracted, character, method=method, confidence=1.0)

        scored = _score_candidates(incoming_names, existing_characters)
        high_confidence = [item for item in scored if item[0] >= _HIGH_CONFIDENCE]
        if not direct_matches and len(high_confidence) == 1:
            confidence, character = high_confidence[0]
            logger.info("entity matched character_id=%d method=heuristic", character.id)
            return _merge_result(
                extracted,
                character,
                method="heuristic",
                confidence=confidence,
            )

        candidate_map = {character.id: character for _, character in scored}
        for character, _ in direct_matches:
            candidate_map[character.id] = character
        llm_candidates = sorted(
            candidate_map.values(),
            key=lambda character: _candidate_best_score(incoming_names, character),
            reverse=True,
        )[:_MAX_LLM_CANDIDATES]

        if not llm_candidates or self._llm_service is None:
            reason = "no plausible candidates" if not llm_candidates else "ambiguous without LLM"
            return _create_result(extracted, method="new", confidence=1.0, reason=reason)

        logger.info("entity resolution LLM fallback candidates=%d", len(llm_candidates))
        decision = await self._llm_service.resolve_character(
            extracted=extracted,
            candidates=llm_candidates,
        )
        if (
            decision.action == "merge"
            and decision.character_id is not None
            and decision.confidence >= self._llm_merge_threshold
        ):
            matched = candidate_map.get(decision.character_id)
            if matched is not None:
                logger.info("entity matched character_id=%d method=llm", matched.id)
                return _merge_result(
                    extracted,
                    matched,
                    method="llm",
                    confidence=decision.confidence,
                    reason=decision.reason,
                )

        return _create_result(
            extracted,
            method="llm",
            confidence=decision.confidence,
            reason=decision.reason,
        )


def normalize_character_name(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name).casefold()
    characters: list[str] = []
    for character in normalized:
        if unicodedata.category(character) == "Mn":
            continue
        characters.append(character if character.isalnum() else " ")
    return " ".join("".join(characters).split())


def _direct_matches(
    incoming_names: Sequence[str], existing: Sequence[CharacterIdentity]
) -> list[tuple[CharacterIdentity, ResolutionMethod]]:
    incoming_keys = {normalize_character_name(name) for name in incoming_names}
    matches: dict[int, tuple[CharacterIdentity, ResolutionMethod]] = {}
    for character in existing:
        canonical_key = normalize_character_name(character.canonical_name)
        if canonical_key in incoming_keys:
            matches[character.id] = (character, "exact")
            continue
        alias_keys = {normalize_character_name(alias) for alias in character.aliases}
        if incoming_keys & alias_keys:
            matches[character.id] = (character, "alias")
    return list(matches.values())


def _score_candidates(
    incoming_names: Sequence[str], existing: Sequence[CharacterIdentity]
) -> list[tuple[float, CharacterIdentity]]:
    scored = [
        (_candidate_best_score(incoming_names, character), character) for character in existing
    ]
    return sorted(
        (item for item in scored if item[0] >= _PLAUSIBLE_CONFIDENCE),
        key=lambda item: item[0],
        reverse=True,
    )


def _candidate_best_score(incoming_names: Sequence[str], character: CharacterIdentity) -> float:
    existing_names = [character.canonical_name, *character.aliases]
    return max(
        _name_similarity(incoming, existing)
        for incoming in incoming_names
        for existing in existing_names
    )


def _name_similarity(left: str, right: str) -> float:
    left_normalized = normalize_character_name(left)
    right_normalized = normalize_character_name(right)
    if not left_normalized or not right_normalized:
        return 0.0
    if left_normalized == right_normalized:
        return 1.0
    if left_normalized in _GENERIC_ROLE_NAMES or right_normalized in _GENERIC_ROLE_NAMES:
        return 0.0

    left_titles, left_core = _split_titles(left_normalized)
    right_titles, right_core = _split_titles(right_normalized)
    if left_core and left_core == right_core and (left_titles or right_titles):
        return 0.97
    if (
        left_titles & right_titles
        and left_core
        and right_core
        and _one_token_extension(left_core, right_core)
    ):
        return 0.92
    if _conservative_chinese_suffix_match(left_normalized, right_normalized):
        return 0.91

    sequence_score = SequenceMatcher(None, left_normalized, right_normalized).ratio()
    left_tokens = set(left_core)
    right_tokens = set(right_core)
    token_score = 0.0
    if left_tokens and right_tokens:
        token_score = len(left_tokens & right_tokens) / min(len(left_tokens), len(right_tokens))
        token_score *= 0.75
    return max(sequence_score, token_score)


def _split_titles(normalized_name: str) -> tuple[set[str], tuple[str, ...]]:
    tokens = normalized_name.split()
    titles: set[str] = set()
    while tokens and tokens[0] in _HONORIFICS:
        titles.add(tokens.pop(0))
    return titles, tuple(tokens)


def _one_token_extension(left: tuple[str, ...], right: tuple[str, ...]) -> bool:
    shorter, longer = (left, right) if len(left) <= len(right) else (right, left)
    return len(longer) == len(shorter) + 1 and longer[: len(shorter)] == shorter


def _conservative_chinese_suffix_match(left: str, right: str) -> bool:
    if " " in left or " " in right:
        return False
    shorter, longer = (left, right) if len(left) <= len(right) else (right, left)
    if shorter in _GENERIC_CHINESE_NAMES or len(shorter) < 2:
        return False
    return len(longer) == len(shorter) + 1 and longer.endswith(shorter)


def _unique_names(names: Sequence[str]) -> list[str]:
    unique: list[str] = []
    seen: set[str] = set()
    for name in names:
        key = normalize_character_name(name)
        if key and key not in seen:
            seen.add(key)
            unique.append(name.strip())
    return unique


def _merge_result(
    extracted: ExtractedCharacter,
    character: CharacterIdentity,
    *,
    method: ResolutionMethod,
    confidence: float,
    reason: str | None = None,
) -> EntityResolutionResult:
    preferred_name = _preferred_canonical_name(character.canonical_name, extracted.name)
    existing_keys = {
        normalize_character_name(preferred_name),
        *(normalize_character_name(alias) for alias in character.aliases),
    }
    aliases_to_add = [
        name
        for name in _unique_names([character.canonical_name, extracted.name, *extracted.aliases])
        if normalize_character_name(name) not in existing_keys
    ]
    return EntityResolutionResult(
        action="merge",
        matched_character_id=character.id,
        canonical_name=preferred_name,
        aliases_to_add=aliases_to_add,
        method=method,
        confidence=confidence,
        reason=reason or f"matched by {method}",
    )


def _create_result(
    extracted: ExtractedCharacter,
    *,
    method: ResolutionMethod,
    confidence: float,
    reason: str,
) -> EntityResolutionResult:
    canonical_key = normalize_character_name(extracted.name)
    aliases = [
        alias
        for alias in _unique_names(extracted.aliases)
        if normalize_character_name(alias) != canonical_key
    ]
    return EntityResolutionResult(
        action="create",
        matched_character_id=None,
        canonical_name=extracted.name,
        aliases_to_add=aliases,
        method=method,
        confidence=confidence,
        reason=reason,
    )


_GENERIC_ROLE_NAMES = {
    "reader",
    "male reader",
    "female reader",
    "narrator",
    "protagonist",
    "读者",
    "男读者",
    "女读者",
    "叙述者",
    "主人公",
    "你",
    "我",
}

_MAIN_READER_ROLE_NAMES = {"reader", "male reader", "you", "读者", "男读者", "你"}
_FEMALE_READER_ROLE_NAMES = {"female reader", "女读者"}


def _generic_role_conflict(incoming_names: Sequence[str], character: CharacterIdentity) -> bool:
    """Keep the frame reader and female reader separate, even through loose aliases."""
    incoming_keys = {normalize_character_name(name) for name in incoming_names}
    existing_key = normalize_character_name(character.canonical_name)
    return (
        existing_key in _MAIN_READER_ROLE_NAMES and bool(incoming_keys & _FEMALE_READER_ROLE_NAMES)
    ) or (
        existing_key in _FEMALE_READER_ROLE_NAMES and bool(incoming_keys & _MAIN_READER_ROLE_NAMES)
    )


def _preferred_canonical_name(existing: str, incoming: str) -> str:
    existing_key = normalize_character_name(existing)
    incoming_key = normalize_character_name(incoming)
    if existing_key in _GENERIC_ROLE_NAMES and incoming_key not in _GENERIC_ROLE_NAMES:
        return incoming.strip()
    return existing
