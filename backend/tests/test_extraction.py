from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from app.models.enums import RelationshipType
from app.schemas.extraction import ChapterExtraction
from app.services.extraction import (
    align_equivalent_evidence_to_source,
    qualify_embedded_narrators,
    validate_extraction_evidence,
)


def valid_extraction_data() -> dict[str, Any]:
    return {
        "summary": "甄士隐在梦中见到一僧一道，醒后遇见他们。",
        "narrative_segments": [
            {
                "narrative_scope": "frame",
                "narrative_work": None,
                "summary": "甄士隐梦遇僧道。",
            }
        ],
        "characters": [
            {
                "narrative_scope": "frame",
                "narrative_work": None,
                "name": "甄士隐",
                "aliases": [],
                "description": "居住在葫芦庙旁的乡宦。",
            },
            {
                "narrative_scope": "frame",
                "narrative_work": None,
                "name": "贾雨村",
                "aliases": ["雨村"],
                "description": None,
            },
        ],
        "events": [
            {
                "narrative_scope": "frame",
                "narrative_work": None,
                "title": "甄士隐梦遇僧道",
                "description": "甄士隐在梦中听见一僧一道谈论通灵宝玉。",
                "characters": ["甄士隐"],
                "importance": 4,
                "evidence": "忽见那厢来了一僧一道，且行且谈。",
            }
        ],
        "relationships": [
            {
                "narrative_scope": "frame",
                "narrative_work": None,
                "source": "甄士隐",
                "target": "贾雨村",
                "relationship_type": "friend",
                "description": "二人时常交往。",
                "evidence": "故士隐常与他交接。",
            }
        ],
    }


def test_valid_chapter_extraction() -> None:
    extraction = ChapterExtraction.model_validate(valid_extraction_data())

    assert extraction.events[0].importance == 4
    assert extraction.characters[1].description is None
    assert extraction.relationships[0].relationship_type is RelationshipType.FRIEND


@pytest.mark.parametrize("importance", [0, 6, "4", 4.5])
def test_importance_is_a_strict_integer_in_range(importance: object) -> None:
    payload = valid_extraction_data()
    payload["events"][0]["importance"] = importance

    with pytest.raises(ValidationError):
        ChapterExtraction.model_validate(payload)


def test_unknown_fields_are_rejected() -> None:
    payload = valid_extraction_data()
    payload["theme"] = "fate"

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ChapterExtraction.model_validate(payload)


def test_nullable_fields_remain_required() -> None:
    payload = valid_extraction_data()
    del payload["characters"][0]["description"]

    with pytest.raises(ValidationError, match="Field required"):
        ChapterExtraction.model_validate(payload)


def test_embedded_items_require_a_work_title() -> None:
    payload = valid_extraction_data()
    payload["events"][0]["narrative_scope"] = "embedded"

    with pytest.raises(ValidationError, match="require narrative_work"):
        ChapterExtraction.model_validate(payload)


def test_generic_embedded_narrator_is_qualified_by_work() -> None:
    payload = valid_extraction_data()
    payload["characters"][0].update(
        {"name": "我", "narrative_scope": "embedded", "narrative_work": "寒冬夜行人"}
    )
    payload["events"][0].update(
        {
            "characters": ["我"],
            "narrative_scope": "embedded",
            "narrative_work": "寒冬夜行人",
        }
    )
    extraction = ChapterExtraction.model_validate(payload)

    assert qualify_embedded_narrators(extraction) == 1
    assert extraction.characters[0].name == "《寒冬夜行人》的无名叙述者"
    assert extraction.events[0].characters == ["《寒冬夜行人》的无名叙述者"]


def test_relationship_enum_and_distinct_characters_are_enforced() -> None:
    invalid_type = valid_extraction_data()
    invalid_type["relationships"][0]["relationship_type"] = "mentor"
    with pytest.raises(ValidationError):
        ChapterExtraction.model_validate(invalid_type)

    same_character = deepcopy(valid_extraction_data())
    same_character["relationships"][0]["target"] = "甄士隐"
    with pytest.raises(ValidationError, match="source and target must differ"):
        ChapterExtraction.model_validate(same_character)


def test_json_schema_is_closed_and_nullable_fields_are_required() -> None:
    schema = ChapterExtraction.model_json_schema(mode="validation")

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "summary",
        "narrative_segments",
        "characters",
        "events",
        "relationships",
    }
    character_schema = schema["$defs"]["ExtractedCharacter"]
    event_schema = schema["$defs"]["ExtractedEvent"]
    relationship_schema = schema["$defs"]["ExtractedRelationship"]
    assert character_schema["additionalProperties"] is False
    assert event_schema["additionalProperties"] is False
    assert relationship_schema["additionalProperties"] is False
    assert "description" in character_schema["required"]
    assert "evidence" in relationship_schema["required"]


def test_evidence_must_be_an_exact_source_substring() -> None:
    extraction = ChapterExtraction.model_validate(valid_extraction_data())
    source = "忽见那厢来了一僧一道，且行且谈。后来写道：故士隐常与他交接。"

    validate_extraction_evidence(extraction, source)

    extraction.events[0].evidence = "原文里不存在的证据"
    with pytest.raises(ValueError, match="evidence absent from source"):
        validate_extraction_evidence(extraction, source)


def test_punctuation_only_evidence_variant_is_aligned_to_exact_source() -> None:
    extraction = ChapterExtraction.model_validate(valid_extraction_data())
    source = "璜大奶奶说道：“这秦钟是贾门的亲戚，难道荣儿不是贾门的亲戚？也别太势利了！”"
    extraction.events[0].evidence = "璜大奶奶说道：'这秦钟是贾门的亲戚，难道荣儿不是贾门的亲戚？'"

    aligned = align_equivalent_evidence_to_source(extraction, source)

    assert aligned == 1
    assert extraction.events[0].evidence == (
        "璜大奶奶说道：“这秦钟是贾门的亲戚，难道荣儿不是贾门的亲戚"
    )
    assert extraction.events[0].evidence in source


def test_textual_paraphrase_is_not_aligned() -> None:
    extraction = ChapterExtraction.model_validate(valid_extraction_data())
    extraction.events[0].evidence = "璜大奶奶非常生气，决定去宁府理论。"

    aligned = align_equivalent_evidence_to_source(extraction, "璜大奶奶听了怒从心上起。")

    assert aligned == 0


def test_noncontiguous_model_quote_uses_a_long_exact_source_subspan() -> None:
    extraction = ChapterExtraction.model_validate(valid_extraction_data())
    source = (
        "诊毕了，说道：“我们外边去坐罢。”贾蓉陪先生出去，于是写了方子，"
        "递与贾蓉，上写的是：益气养荣补脾和肝汤。"
    )
    event = extraction.events[0]
    event.evidence = (
        "诊毕了，说道：'我们外边去坐罢。'……于是写了方子，递与贾蓉，上写的是：益气养荣补脾和肝汤……"
    )

    aligned = align_equivalent_evidence_to_source(extraction, source)

    assert aligned == 1
    assert event.evidence in source
    assert len(event.evidence) >= 12
