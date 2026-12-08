from enum import StrEnum


class NovelStatus(StrEnum):
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class RelationshipType(StrEnum):
    FAMILY = "family"
    ROMANTIC = "romantic"
    FRIEND = "friend"
    ENEMY = "enemy"
    COLLEAGUE = "colleague"
    OTHER = "other"


class NarrativeScope(StrEnum):
    FRAME = "frame"
    EMBEDDED = "embedded"
    PARATEXT = "paratext"
