from sqlalchemy.orm import configure_mappers

from app.db.base import Base
from app.models import Novel, NovelStatus


def test_all_v1_tables_are_registered() -> None:
    configure_mappers()

    assert set(Base.metadata.tables) == {
        "novels",
        "chapters",
        "characters",
        "character_aliases",
        "events",
        "event_characters",
        "relationships",
    }


def test_novel_insert_defaults_are_declared() -> None:
    status_default = Novel.__table__.c.status.default
    total_default = Novel.__table__.c.total_chapters.default
    processed_default = Novel.__table__.c.processed_chapters.default

    assert status_default is not None
    assert total_default is not None
    assert processed_default is not None
    assert status_default.arg is NovelStatus.PROCESSING
    assert total_default.arg == 0
    assert processed_default.arg == 0
