import json
from collections.abc import Sequence

from app.schemas.entity_resolution import CharacterIdentity, CharacterResolutionDecision
from app.schemas.extraction import ExtractedCharacter

ENTITY_RESOLUTION_SYSTEM_PROMPT = """Decide whether one newly extracted character is the same
person as exactly one candidate character from earlier chapters.

Be conservative. Merge only when the available names, aliases, descriptions, titles, and context
provide strong evidence of identity. Shared surnames, family names, roles, or common given names are
not enough. Different generations and people with similar names must remain separate. Titles and
short forms may refer to the same person, but uncertainty must result in action=create.

Candidates are already restricted to the same narrative scope and embedded work. Never merge
across narrative layers. Within the frame story, second-person forms such as “you”, “reader”, and
“male reader” may be the same recurring protagonist when descriptions and aliases support it. A
generic role may be replaced by a later revealed proper name. Within embedded works, generic
narrator roles remain specific to that named work.

Return only the supplied schema. For action=merge, character_id must be one of the provided
candidate IDs. For action=create, character_id must be null. Confidence is from 0 to 1.
"""


def build_character_resolution_messages(
    extracted: ExtractedCharacter, candidates: Sequence[CharacterIdentity]
) -> list[dict[str, str]]:
    if not candidates:
        raise ValueError("entity resolution requires at least one candidate")
    payload = {
        "new_character": extracted.model_dump(mode="json"),
        "candidates": [candidate.model_dump(mode="json") for candidate in candidates],
    }
    return [
        {"role": "system", "content": ENTITY_RESOLUTION_SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def validate_character_resolution_decision(
    decision: CharacterResolutionDecision, candidates: Sequence[CharacterIdentity]
) -> None:
    candidate_ids = {candidate.id for candidate in candidates}
    if decision.action == "merge" and decision.character_id not in candidate_ids:
        raise ValueError("LLM selected a character outside the candidate set")
