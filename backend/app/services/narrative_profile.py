from dataclasses import dataclass


def _normalize(name: str) -> str:
    # Imported lazily so this module can be loaded by entity resolution.
    from app.services.entity_resolution import normalize_character_name

    return normalize_character_name(name)


@dataclass(frozen=True, slots=True)
class NarrativeProfile:
    """Optional role-separation rules.

    The default profile is empty. Book-specific casts (for example two reader
    roles that must stay distinct) belong here, supplied from configuration,
    rather than in the default extraction prompt.
    """

    separated_role_groups: tuple[frozenset[str], ...] = ()

    def roles_conflict(self, incoming_names: list[str], canonical_name: str) -> bool:
        if len(self.separated_role_groups) < 2:
            return False
        incoming_keys = {_normalize(name) for name in incoming_names}
        existing_key = _normalize(canonical_name)
        existing_group = _group_index(self, existing_key)
        if existing_group is None:
            return False
        for key in incoming_keys:
            other_group = _group_index(self, key)
            if other_group is not None and other_group != existing_group:
                return True
        return False


def narrative_profile_from_settings(value: str) -> NarrativeProfile:
    """Parse ``group1|group1;group2|group2`` into normalized role groups."""
    groups: list[frozenset[str]] = []
    for raw_group in value.split(";"):
        names = {_normalize(part) for part in raw_group.split("|") if part.strip()}
        names.discard("")
        if names:
            groups.append(frozenset(names))
    return NarrativeProfile(tuple(groups))


def role_separation_instruction(profile: NarrativeProfile) -> str:
    if len(profile.separated_role_groups) < 2:
        return ""
    lines = [
        "Configured role separation: names in different groups below are different people. "
        "Never alias or merge across groups unless the source explicitly gives both roles "
        "to the same named person."
    ]
    for index, group in enumerate(profile.separated_role_groups, start=1):
        lines.append(f"- Group {index}: {', '.join(sorted(group))}")
    return "\n".join(lines)


def _group_index(profile: NarrativeProfile, normalized_name: str) -> int | None:
    for index, group in enumerate(profile.separated_role_groups):
        if normalized_name in group:
            return index
    return None
