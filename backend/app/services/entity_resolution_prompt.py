import json
from collections.abc import Sequence

from app.schemas.entity_resolution import (
    CharacterIdentity,
    CharacterResolutionBatch,
    CharacterResolutionDecision,
)
from app.schemas.extraction import ExtractedCharacter
from app.services.narrative_profile import NarrativeProfile, role_separation_instruction

_RESOLUTION_RULES = """Be conservative. Merge only when the available names, aliases, descriptions,
titles, and context provide strong evidence of identity. Shared surnames, family names, roles, or
common given names are not enough. Different generations and people with similar names must remain
separate. Titles and short forms may refer to the same person, but uncertainty must result in
action=create.

Candidates are already restricted to the same narrative scope and embedded work. Never merge
across narrative layers. Within one layer, second-person or role labels may be the same recurring
person when descriptions and aliases support it. A generic role may be replaced by a later revealed
proper name. Do not merge role labels that the text treats as different people. Within embedded
works, generic narrator roles remain specific to that named work.
"""

ENTITY_RESOLUTION_SYSTEM_PROMPT = f"""Decide whether one newly extracted character is the same
person as exactly one candidate character from earlier chapters.

{_RESOLUTION_RULES}
Return only the supplied schema. For action=merge, character_id must be one of the provided
candidate IDs. For action=create, character_id must be null. Confidence is from 0 to 1.
"""

ENTITY_RESOLUTION_BATCH_SYSTEM_PROMPT = f"""Decide whether each newly extracted character is the
same person as exactly one of that character's own candidates.

{_RESOLUTION_RULES}
The input is a JSON object with "items". Each item has "index", "new_character", and "candidates".
Decide each item independently against only that item's candidates. Return one decision per input
index. For action=merge, character_id must be one of that item's candidate IDs. For action=create,
character_id must be null. Confidence is from 0 to 1.
"""


def build_character_resolution_messages(
    extracted: ExtractedCharacter,
    candidates: Sequence[CharacterIdentity],
    *,
    narrative_profile: NarrativeProfile | None = None,
) -> list[dict[str, str]]:
    if not candidates:
        raise ValueError("entity resolution requires at least one candidate")
    payload = {
        "new_character": extracted.model_dump(mode="json"),
        "candidates": [candidate.model_dump(mode="json") for candidate in candidates],
    }
    return [
        {
            "role": "system",
            "content": _with_role_separation(ENTITY_RESOLUTION_SYSTEM_PROMPT, narrative_profile),
        },
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def build_character_resolution_batch_messages(
    items: Sequence[tuple[ExtractedCharacter, Sequence[CharacterIdentity]]],
    *,
    narrative_profile: NarrativeProfile | None = None,
) -> list[dict[str, str]]:
    if not items:
        raise ValueError("entity resolution batch requires at least one character")
    payload = {
        "items": [
            {
                "index": index,
                "new_character": extracted.model_dump(mode="json"),
                "candidates": [candidate.model_dump(mode="json") for candidate in candidates],
            }
            for index, (extracted, candidates) in enumerate(items)
        ]
    }
    return [
        {
            "role": "system",
            "content": _with_role_separation(
                ENTITY_RESOLUTION_BATCH_SYSTEM_PROMPT, narrative_profile
            ),
        },
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def _with_role_separation(prompt: str, narrative_profile: NarrativeProfile | None) -> str:
    separation = role_separation_instruction(narrative_profile or NarrativeProfile())
    if not separation:
        return prompt
    return f"{prompt.rstrip()}\n\n{separation}\n"


def validate_character_resolution_decision(
    decision: CharacterResolutionDecision, candidates: Sequence[CharacterIdentity]
) -> None:
    candidate_ids = {candidate.id for candidate in candidates}
    if decision.action == "merge" and decision.character_id not in candidate_ids:
        raise ValueError("LLM selected a character outside the candidate set")


def validate_character_resolution_batch(
    batch: CharacterResolutionBatch,
    items: Sequence[tuple[ExtractedCharacter, Sequence[CharacterIdentity]]],
) -> None:
    if len(batch.decisions) != len(items):
        raise ValueError("LLM returned the wrong number of character decisions")
    seen: set[int] = set()
    for decision in batch.decisions:
        if decision.index in seen or not 0 <= decision.index < len(items):
            raise ValueError("LLM returned a duplicate or unknown character index")
        seen.add(decision.index)
        _extracted, candidates = items[decision.index]
        validate_character_resolution_decision(
            CharacterResolutionDecision(
                action=decision.action,
                character_id=decision.character_id,
                confidence=decision.confidence,
                reason=decision.reason,
            ),
            candidates,
        )
