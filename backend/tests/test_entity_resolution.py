from collections.abc import Sequence

import pytest
from pydantic import ValidationError

from app.models.enums import NarrativeScope
from app.schemas.entity_resolution import CharacterIdentity, CharacterResolutionDecision
from app.schemas.extraction import ExtractedCharacter
from app.services.entity_resolution import EntityResolutionService, normalize_character_name
from app.services.narrative_profile import narrative_profile_from_settings


def extracted(
    name: str, *, aliases: list[str] | None = None, description: str | None = None
) -> ExtractedCharacter:
    return ExtractedCharacter(
        name=name,
        aliases=aliases or [],
        description=description,
        narrative_scope=NarrativeScope.FRAME,
        narrative_work=None,
    )


def identity(
    character_id: int,
    name: str,
    *,
    aliases: list[str] | None = None,
    description: str | None = None,
) -> CharacterIdentity:
    return CharacterIdentity(
        id=character_id,
        canonical_name=name,
        aliases=aliases or [],
        description=description,
        narrative_scope=NarrativeScope.FRAME,
        narrative_work=None,
    )


class FakeResolutionProvider:
    def __init__(self, decision: CharacterResolutionDecision) -> None:
        self.decision = decision
        self.calls: list[tuple[ExtractedCharacter, Sequence[CharacterIdentity]]] = []

    async def resolve_character(
        self,
        *,
        extracted: ExtractedCharacter,
        candidates: Sequence[CharacterIdentity],
    ) -> CharacterResolutionDecision:
        self.calls.append((extracted, candidates))
        return self.decision


def test_name_normalization_handles_unicode_spacing_and_punctuation() -> None:
    assert normalize_character_name("  Colonel  Aureliano Buendía ") == (
        "colonel aureliano buendia"
    )
    assert normalize_character_name("Jean-Luc") == normalize_character_name("jean luc")
    assert normalize_character_name("贾 宝玉") == "贾 宝玉"


@pytest.mark.asyncio
async def test_exact_and_alias_matches_do_not_call_llm() -> None:
    provider = FakeResolutionProvider(
        CharacterResolutionDecision(
            action="create", character_id=None, confidence=1.0, reason="unused"
        )
    )
    service = EntityResolutionService(provider)
    characters = [identity(1, "贾宝玉", aliases=["宝二爷"])]

    exact = await service.resolve(extracted("贾宝玉"), characters)
    alias = await service.resolve(extracted("宝二爷"), characters)

    assert exact.action == "merge"
    assert exact.method == "exact"
    assert alias.action == "merge"
    assert alias.method == "alias"
    assert provider.calls == []


@pytest.mark.asyncio
async def test_aureliano_title_and_full_name_merge_conservatively() -> None:
    service = EntityResolutionService()
    aureliano = identity(1, "Aureliano")

    titled = await service.resolve(extracted("Colonel Aureliano"), [aureliano])
    assert titled.action == "merge"
    assert titled.method == "heuristic"
    assert titled.aliases_to_add == ["Colonel Aureliano"]

    updated = identity(1, "Aureliano", aliases=titled.aliases_to_add)
    full_name = await service.resolve(extracted("Colonel Aureliano Buendía"), [updated])
    assert full_name.action == "merge"
    assert full_name.matched_character_id == 1
    assert full_name.aliases_to_add == ["Colonel Aureliano Buendía"]

    distinct_person = await service.resolve(extracted("Aureliano José"), [updated])
    assert distinct_person.action == "create"
    assert distinct_person.matched_character_id is None


@pytest.mark.asyncio
async def test_chinese_short_name_merge_blocks_generic_roles() -> None:
    service = EntityResolutionService()

    short_name = await service.resolve(extracted("宝玉"), [identity(1, "贾宝玉")])
    generic_role = await service.resolve(extracted("夫人"), [identity(2, "王夫人")])

    assert short_name.action == "merge"
    assert short_name.method == "heuristic"
    assert generic_role.action == "create"


@pytest.mark.asyncio
async def test_ambiguous_name_uses_structured_llm_fallback() -> None:
    provider = FakeResolutionProvider(
        CharacterResolutionDecision(
            action="merge",
            character_id=2,
            confidence=0.96,
            reason="The chapter context identifies Anna Pavlovna.",
        )
    )
    service = EntityResolutionService(provider)

    result = await service.resolve(
        extracted("Anna", description="The salon hostess."),
        [
            identity(1, "Anna Karenina"),
            identity(2, "Anna Pavlovna", description="A salon hostess."),
        ],
    )

    assert result.action == "merge"
    assert result.matched_character_id == 2
    assert result.method == "llm"
    assert len(provider.calls) == 1
    assert {candidate.id for candidate in provider.calls[0][1]} == {1, 2}


@pytest.mark.asyncio
async def test_low_confidence_llm_merge_defaults_to_create() -> None:
    provider = FakeResolutionProvider(
        CharacterResolutionDecision(
            action="merge",
            character_id=1,
            confidence=0.6,
            reason="The shared given name is not enough.",
        )
    )
    service = EntityResolutionService(provider, llm_merge_threshold=0.85)

    result = await service.resolve(extracted("Anna"), [identity(1, "Anna Karenina")])

    assert result.action == "create"
    assert result.method == "llm"
    assert result.canonical_name == "Anna"


@pytest.mark.asyncio
async def test_unrelated_name_creates_without_spending_llm_call() -> None:
    provider = FakeResolutionProvider(
        CharacterResolutionDecision(action="merge", character_id=1, confidence=1.0, reason="unused")
    )
    service = EntityResolutionService(provider)

    result = await service.resolve(
        extracted("Gregor Samsa"),
        [identity(1, "Anna Karenina"), identity(2, "Pierre Bezukhov")],
    )

    assert result.action == "create"
    assert result.method == "new"
    assert provider.calls == []


@pytest.mark.asyncio
async def test_same_name_in_different_narrative_layers_stays_separate() -> None:
    service = EntityResolutionService()
    embedded = identity(1, "Narrator").model_copy(
        update={"narrative_scope": NarrativeScope.EMBEDDED, "narrative_work": "Inner Book"}
    )

    result = await service.resolve(extracted("Narrator"), [embedded])

    assert result.action == "create"


@pytest.mark.asyncio
async def test_default_profile_does_not_special_case_reader_roles() -> None:
    service = EntityResolutionService()

    result = await service.resolve(
        extracted("女读者", aliases=["读者"]),
        [identity(1, "读者", aliases=["你"])],
    )

    assert result.action == "merge"
    assert result.method == "exact"


@pytest.mark.asyncio
async def test_configured_role_groups_stay_separate() -> None:
    provider = FakeResolutionProvider(
        CharacterResolutionDecision(
            action="merge", character_id=1, confidence=1.0, reason="must not be called"
        )
    )
    profile = narrative_profile_from_settings("reader|you|读者|你|男读者;female reader|女读者")
    service = EntityResolutionService(provider, narrative_profile=profile)

    result = await service.resolve(
        extracted("女读者", aliases=["读者"]),
        [identity(1, "读者", aliases=["你"])],
    )

    assert result.action == "create"
    assert result.canonical_name == "女读者"
    assert provider.calls == []


class BatchResolutionProvider:
    def __init__(self) -> None:
        self.single_calls = 0
        self.batch_items = 0

    async def resolve_character(
        self,
        *,
        extracted: ExtractedCharacter,
        candidates: Sequence[CharacterIdentity],
    ) -> CharacterResolutionDecision:
        self.single_calls += 1
        return CharacterResolutionDecision(
            action="create", character_id=None, confidence=0.2, reason="separate"
        )

    async def resolve_characters(
        self,
        *,
        items: Sequence[tuple[ExtractedCharacter, Sequence[CharacterIdentity]]],
    ) -> list[CharacterResolutionDecision]:
        self.batch_items += len(items)
        return [
            CharacterResolutionDecision(
                action="merge",
                character_id=2,
                confidence=0.96,
                reason="The chapter context identifies Anna Pavlovna.",
            ),
            CharacterResolutionDecision(
                action="create", character_id=None, confidence=0.3, reason="not the same"
            ),
        ]


@pytest.mark.asyncio
async def test_ambiguous_names_in_one_chapter_share_one_llm_call() -> None:
    provider = BatchResolutionProvider()
    service = EntityResolutionService(provider)
    existing = [
        identity(1, "Anna Karenina"),
        identity(2, "Anna Pavlovna", description="A salon hostess."),
    ]

    resolved = await service.resolve_chapter(
        [
            extracted("Anna", description="The salon hostess."),
            extracted("Anna", description="The same hostess again."),
        ],
        existing,
    )

    assert provider.batch_items == 2
    assert provider.single_calls == 0
    assert resolved[0].resolution.action == "merge"
    assert resolved[0].resolution.matched_character_id == 2
    assert resolved[1].resolution.action == "merge"
    assert resolved[1].resolution.method == "alias"
    assert resolved[1].resolution_id == 2


@pytest.mark.asyncio
async def test_resolution_without_batch_method_falls_back_to_one_call_each() -> None:
    provider = FakeResolutionProvider(
        CharacterResolutionDecision(
            action="create", character_id=None, confidence=0.4, reason="distinct"
        )
    )
    service = EntityResolutionService(provider)

    await service.resolve_chapter(
        [extracted("Anna"), extracted("Anya")],
        [identity(1, "Anna Karenina"), identity(2, "Anna Pavlovna")],
    )

    assert len(provider.calls) == 2


def test_resolution_decision_requires_consistent_character_id() -> None:
    with pytest.raises(ValidationError, match="require character_id"):
        CharacterResolutionDecision(
            action="merge", character_id=None, confidence=0.9, reason="invalid"
        )
    with pytest.raises(ValidationError, match="null character_id"):
        CharacterResolutionDecision(
            action="create", character_id=1, confidence=0.9, reason="invalid"
        )
