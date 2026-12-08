import json
from collections.abc import Sequence

from app.schemas.synthesis import BookSynthesis, EmbeddedWorkSummary

SYNTHESIS_SYSTEM_PROMPT = """You synthesize a whole novel from already validated chapter
extractions. Return only the supplied JSON schema. Preserve narrative architecture: distinguish the
frame story, every embedded work, and paratext. Do not blend characters or events from different
narrative layers. The overview should explain the whole book concisely; frame_summary should follow
only the frame plot; embedded_works should contain one consolidated entry per embedded title in
order of first appearance; structural_note should explain how the layers interact without making
unsupported claims about authorial intent. Use only facts in the supplied chapter data."""


def build_book_synthesis_messages(
    *, title: str, chapter_data: Sequence[dict[str, object]]
) -> list[dict[str, str]]:
    if not title.strip():
        raise ValueError("book title must not be empty")
    if not chapter_data:
        raise ValueError("chapter data must not be empty")
    payload = {"title": title.strip(), "chapters": list(chapter_data)}
    return [
        {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def deterministic_synthesis(title: str, chapter_data: Sequence[dict[str, object]]) -> BookSynthesis:
    summaries = [str(chapter.get("summary") or "").strip() for chapter in chapter_data]
    summaries = [summary for summary in summaries if summary]
    frame_parts: list[str] = []
    embedded: dict[str, list[str]] = {}
    for chapter in chapter_data:
        raw_segments = chapter.get("narrative_segments")
        segments = raw_segments if isinstance(raw_segments, list) else []
        for segment in segments:
            if not isinstance(segment, dict):
                continue
            scope = segment.get("narrative_scope")
            summary = str(segment.get("summary") or "").strip()
            if scope == "frame" and summary:
                frame_parts.append(summary)
            elif scope == "embedded" and summary:
                work = str(segment.get("narrative_work") or "未命名书中书")
                embedded.setdefault(work, []).append(summary)
    overview = " ".join(summaries[:4]) or f"《{title}》已完成结构化解析。"
    frame_summary = " ".join(frame_parts) or overview
    return BookSynthesis(
        overview=overview[:8_000],
        frame_summary=frame_summary[:8_000],
        embedded_works=[
            EmbeddedWorkSummary(
                title=work,
                summary=" ".join(parts)[:8_000],
                connection_to_frame="该故事由主线人物阅读、追寻或讨论。",
            )
            for work, parts in embedded.items()
        ],
        structural_note="作品包含主线叙事与相互区分的嵌入故事；本总结按叙事层组织。",
    )
