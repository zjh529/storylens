from pathlib import Path

import pytest
from ebooklib import epub

from app.services.book_parser import (
    BookParseError,
    UnsupportedBookFormatError,
    parse_book,
    parse_epub,
    parse_txt,
    split_text_into_chapters,
)


def test_parse_utf8_txt_with_chinese_chapter_headings(tmp_path: Path) -> None:
    source = tmp_path / "sample.txt"
    source.write_text(
        "第1章 初见\n第一章的正文。\n\n第2章 重逢\n第二章的正文。",
        encoding="utf-8",
    )

    parsed = parse_txt(source, author="Test Author")

    assert parsed.title == "sample"
    assert parsed.author == "Test Author"
    assert parsed.source_encoding == "utf-8"
    assert parsed.chapter_detection == "heading"
    assert [chapter.chapter_number for chapter in parsed.chapters] == [1, 2]
    assert parsed.chapters[0].title == "第1章 初见"
    assert parsed.chapters[0].raw_text == "第一章的正文。"


def test_chinese_numbered_headings_are_converted() -> None:
    chapters, method, warnings = split_text_into_chapters(
        "第一百一十九回 尘缘将尽\n正文甲\n第一百二十回 故事终章\n正文乙"
    )

    assert method == "heading"
    assert warnings == []
    assert [chapter.chapter_number for chapter in chapters] == [119, 120]


def test_body_reference_to_a_chapter_is_not_a_heading() -> None:
    chapters, method, _ = split_text_into_chapters(
        "第4章 前情\n正文。\n第四回中已经说明过此事，因此这里继续叙述。\n第5章 后事\n另一段正文。"
    )

    assert method == "heading"
    assert len(chapters) == 2
    assert "第四回中已经说明" in chapters[0].raw_text


def test_english_roman_chapter_headings_are_detected() -> None:
    chapters, method, _ = split_text_into_chapters(
        "CHAPTER IV: Arrival\nThe train arrived.\nCHAPTER V Departure\nIt left."
    )

    assert method == "heading"
    assert [chapter.chapter_number for chapter in chapters] == [4, 5]


def test_fallback_split_is_explicit(tmp_path: Path) -> None:
    source = tmp_path / "unstructured.txt"
    source.write_text(("没有章节标题的连续文本。" * 300), encoding="utf-8")

    parsed = parse_txt(source, fallback_chunk_size=1_000)

    assert parsed.chapter_detection == "fallback"
    assert parsed.warnings == ["chapter_headings_not_detected"]
    assert len(parsed.chapters) > 1
    assert parsed.chapters[0].title == "Section 1 (automatic split)"


def test_gb18030_txt_is_decoded(tmp_path: Path) -> None:
    source = tmp_path / "legacy.txt"
    source.write_bytes("第一回 开端\n旧编码正文。".encode("gb18030"))

    parsed = parse_book(source)

    assert parsed.source_encoding == "gb18030"
    assert parsed.chapter_detection == "heading"
    assert parsed.chapters[0].raw_text == "旧编码正文。"


def test_epub_spine_becomes_chapters(tmp_path: Path) -> None:
    source = tmp_path / "sample.epub"
    book = epub.EpubBook()
    book.set_identifier("storylens-test")
    book.set_title("Sample EPUB")
    book.set_language("en")
    book.add_author("Example Author")

    first = epub.EpubHtml(title="Arrival", file_name="arrival.xhtml", lang="en")
    first.content = "<html><body><h1>Arrival</h1><p>Alice arrived.</p></body></html>"
    second = epub.EpubHtml(title="Departure", file_name="departure.xhtml", lang="en")
    second.content = "<html><body><h1>Departure</h1><p>Alice left.</p></body></html>"
    book.add_item(first)
    book.add_item(second)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.toc = (first, second)
    book.spine = ["nav", first, second]
    epub.write_epub(str(source), book)

    parsed = parse_epub(source)

    assert parsed.title == "Sample EPUB"
    assert parsed.author == "Example Author"
    assert parsed.chapter_detection == "epub_spine"
    assert [chapter.title for chapter in parsed.chapters] == ["Arrival", "Departure"]
    assert "Alice arrived." in parsed.chapters[0].raw_text


def test_malformed_epub_has_safe_error(tmp_path: Path) -> None:
    source = tmp_path / "broken.epub"
    source.write_bytes(b"not an epub")

    with pytest.raises(BookParseError, match="Malformed EPUB"):
        parse_epub(source)


def test_unsupported_format_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "book.pdf"
    source.write_bytes(b"unused")

    with pytest.raises(UnsupportedBookFormatError, match="Unsupported book format"):
        parse_book(source)


def test_chinese_section_volume_and_part_headings() -> None:
    chapters, method, warnings = split_text_into_chapters(
        "第1节 启程\n节正文\n第2卷 山河\n卷正文\n第3部 终局\n部正文"
    )

    assert method == "heading"
    assert warnings == []
    assert [chapter.chapter_number for chapter in chapters] == [1, 2, 3]
    assert chapters[0].title == "第1节 启程"
    assert chapters[0].raw_text == "节正文"
    assert chapters[2].title == "第3部 终局"


def test_prologue_and_epilogue_markers_become_chapters() -> None:
    chapters, method, warnings = split_text_into_chapters(
        "楔子\n引子正文\n第1章 开始\n章正文\n尾声\n结尾正文"
    )

    assert method == "heading"
    assert warnings == ["chapter_numbers_renumbered"]
    assert [chapter.chapter_number for chapter in chapters] == [1, 2, 3]
    assert [chapter.title for chapter in chapters] == ["楔子", "第1章 开始", "尾声"]
    assert chapters[0].raw_text == "引子正文"
    assert chapters[2].raw_text == "结尾正文"


def test_english_section_part_prologue_and_epilogue() -> None:
    chapters, method, warnings = split_text_into_chapters(
        "Prologue\nBefore the road.\nSection 2 The Road\nWalking.\nEpilogue: After\nDone."
    )

    assert method == "heading"
    assert warnings == ["chapter_numbers_renumbered"]
    assert [chapter.title for chapter in chapters] == [
        "Prologue",
        "Section 2 The Road",
        "Epilogue: After",
    ]
    assert chapters[1].raw_text == "Walking."


def test_english_volume_and_part_keep_declared_numbers() -> None:
    chapters, method, warnings = split_text_into_chapters(
        "Volume I\nAlpha.\nPart II: Beta\nBeta body."
    )

    assert method == "heading"
    assert warnings == []
    assert [chapter.chapter_number for chapter in chapters] == [1, 2]
    assert chapters[1].title == "Part II: Beta"


def test_epub_section_headings_win_over_spine(tmp_path: Path) -> None:
    source = tmp_path / "sections.epub"
    book = epub.EpubBook()
    book.set_identifier("storylens-sections")
    book.set_title("Sectioned")
    book.set_language("zh")
    document = epub.EpubHtml(title="Body", file_name="body.xhtml", lang="zh")
    document.content = (
        "<html><body><h1>第1节 启程</h1><p>第一节正文。</p>"
        "<h1>第2节 抵达</h1><p>第二节正文。</p></body></html>"
    )
    book.add_item(document)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", document]
    epub.write_epub(str(source), book)

    parsed = parse_epub(source)

    assert parsed.chapter_detection == "heading"
    assert [chapter.title for chapter in parsed.chapters] == ["第1节 启程", "第2节 抵达"]
    assert "第一节正文。" in parsed.chapters[0].raw_text


def test_empty_txt_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "empty.txt"
    source.write_bytes(b"")

    with pytest.raises(BookParseError, match="empty"):
        parse_txt(source)
