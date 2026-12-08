import codecs
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from ebooklib import ITEM_DOCUMENT, epub

from app.schemas.book_parser import ChapterDetectionMethod, ParsedBook, ParsedChapter

DEFAULT_FALLBACK_CHUNK_SIZE = 12_000
MAX_HEADING_LENGTH = 160
MIN_CONFIDENT_SINGLE_HEADING_OFFSET = 500

_CHINESE_NUMBER = r"[0-9]{1,4}|[〇零一二三四五六七八九十百千两]{1,12}"
_CHINESE_HEADING = re.compile(
    rf"^第\s*(?P<number>{_CHINESE_NUMBER})\s*(?P<unit>章|回|节|卷|部)(?P<rest>.*)$"
)
_CHINESE_SPECIAL_HEADING = re.compile(r"^(?P<label>序章|序幕|楔子|尾声)(?P<rest>.*)$")
_ENGLISH_HEADING = re.compile(
    r"^(?P<label>chapter|section|volume|part)\s+"
    r"(?P<number>[0-9]{1,4}|[ivxlcdm]{1,12})(?P<rest>.*)$",
    re.IGNORECASE,
)
_ENGLISH_SPECIAL_HEADING = re.compile(
    r"^(?P<label>prologue|epilogue|prelude|coda)(?P<rest>.*)$",
    re.IGNORECASE,
)
_CHINESE_TITLE_SEPARATORS = set(":：-—")
_ENGLISH_TITLE_SEPARATORS = set(":.-—")
_CHINESE_DIGITS = {
    "〇": 0,
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
_CHINESE_UNITS = {"十": 10, "百": 100, "千": 1_000}
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1_000}


class BookParseError(ValueError):
    """Raised when an input cannot be converted into a usable ParsedBook."""


class UnsupportedBookFormatError(BookParseError):
    """Raised for intentionally unsupported source formats."""


@dataclass(frozen=True, slots=True)
class _Heading:
    start: int
    content_start: int
    number: int | None
    title: str


def parse_book(
    path: str | Path,
    *,
    title: str | None = None,
    author: str | None = None,
    fallback_chunk_size: int = DEFAULT_FALLBACK_CHUNK_SIZE,
) -> ParsedBook:
    """Parse a supported source file without coupling callers to its format."""
    source_path = Path(path)
    suffix = source_path.suffix.lower()
    if suffix == ".txt":
        return parse_txt(
            source_path,
            title=title,
            author=author,
            fallback_chunk_size=fallback_chunk_size,
        )
    if suffix == ".epub":
        return parse_epub(
            source_path,
            title=title,
            author=author,
            fallback_chunk_size=fallback_chunk_size,
        )
    raise UnsupportedBookFormatError(f"Unsupported book format: {suffix or '<none>'}")


def parse_txt(
    path: str | Path,
    *,
    title: str | None = None,
    author: str | None = None,
    fallback_chunk_size: int = DEFAULT_FALLBACK_CHUNK_SIZE,
) -> ParsedBook:
    source_path = _require_file(path)
    try:
        payload = source_path.read_bytes()
    except OSError as exc:
        raise BookParseError(f"Could not read TXT file: {source_path.name}") from exc

    text, encoding = decode_txt(payload)
    chapters, method, warnings = split_text_into_chapters(text, fallback_chunk_size)
    return ParsedBook(
        title=_book_title(title, source_path.stem),
        author=_optional_text(author),
        chapters=chapters,
        source_format="txt",
        source_encoding=encoding,
        chapter_detection=method,
        warnings=warnings,
    )


def parse_epub(
    path: str | Path,
    *,
    title: str | None = None,
    author: str | None = None,
    fallback_chunk_size: int = DEFAULT_FALLBACK_CHUNK_SIZE,
) -> ParsedBook:
    source_path = _require_file(path)
    try:
        book = epub.read_epub(str(source_path))
        documents = _epub_documents(book)
    except Exception as exc:
        raise BookParseError(f"Malformed EPUB file: {source_path.name}") from exc

    if not documents:
        raise BookParseError(f"EPUB contains no readable document content: {source_path.name}")

    warnings: list[str] = []
    combined_text = "\n\n".join(text for _, text in documents)
    chapters, method, detection_warnings = split_text_into_chapters(
        combined_text, fallback_chunk_size
    )
    warnings.extend(detection_warnings)

    if method == "fallback" and len(documents) > 1:
        chapters = [
            ParsedChapter(chapter_number=index, title=document_title, raw_text=text)
            for index, (document_title, text) in enumerate(documents, start=1)
        ]
        method = "epub_spine"
        warnings = [warning for warning in warnings if warning != "chapter_headings_not_detected"]

    metadata_title = _epub_metadata(book, "title")
    metadata_author = _epub_metadata(book, "creator")
    return ParsedBook(
        title=_book_title(title, metadata_title or source_path.stem),
        author=_optional_text(author) or metadata_author,
        chapters=chapters,
        source_format="epub",
        source_encoding="epub/xhtml",
        chapter_detection=method,
        warnings=warnings,
    )


def decode_txt(payload: bytes) -> tuple[str, str]:
    if not payload:
        raise BookParseError("TXT file is empty")

    bom_encodings = (
        (codecs.BOM_UTF32_LE, "utf-32"),
        (codecs.BOM_UTF32_BE, "utf-32"),
        (codecs.BOM_UTF8, "utf-8-sig"),
        (codecs.BOM_UTF16_LE, "utf-16"),
        (codecs.BOM_UTF16_BE, "utf-16"),
    )
    for bom, encoding in bom_encodings:
        if payload.startswith(bom):
            return _validate_decoded_text(payload.decode(encoding)), encoding

    for encoding in ("utf-8", "gb18030"):
        try:
            return _validate_decoded_text(payload.decode(encoding)), encoding
        except UnicodeDecodeError:
            continue

    raise BookParseError("TXT encoding is not supported; use UTF-8, UTF-16, or GB18030")


def split_text_into_chapters(
    text: str, fallback_chunk_size: int = DEFAULT_FALLBACK_CHUNK_SIZE
) -> tuple[list[ParsedChapter], ChapterDetectionMethod, list[str]]:
    if fallback_chunk_size < 1_000:
        raise ValueError("fallback_chunk_size must be at least 1000 characters")

    normalized_text = _normalize_text(text)
    if not normalized_text:
        raise BookParseError("Book contains no readable text")

    # A detected chapter stays whole. Evidence offsets are positions in this
    # text, so long chapters are not split into model-sized chunks here.
    headings = _find_headings(normalized_text)
    if headings and (len(headings) > 1 or headings[0].start <= MIN_CONFIDENT_SINGLE_HEADING_OFFSET):
        chapters, warnings = _chapters_from_headings(normalized_text, headings)
        if chapters:
            return chapters, "heading", warnings

    chunks = _chunk_text(normalized_text, fallback_chunk_size)
    chapters = [
        ParsedChapter(
            chapter_number=index,
            title=f"Section {index} (automatic split)",
            raw_text=chunk,
        )
        for index, chunk in enumerate(chunks, start=1)
    ]
    return chapters, "fallback", ["chapter_headings_not_detected"]


def _require_file(path: str | Path) -> Path:
    source_path = Path(path)
    if not source_path.is_file():
        raise BookParseError(f"Book file does not exist: {source_path}")
    return source_path


def _validate_decoded_text(text: str) -> str:
    if "\x00" in text:
        raise BookParseError("TXT contains unexpected null bytes")
    return text


def _normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").strip()


def _find_headings(text: str) -> list[_Heading]:
    headings: list[_Heading] = []
    offset = 0
    for line_with_end in text.splitlines(keepends=True):
        line = line_with_end.rstrip("\r\n")
        stripped = line.strip()
        parsed = _parse_heading(stripped)
        if parsed is not None:
            number, title = parsed
            headings.append(
                _Heading(
                    start=offset,
                    content_start=offset + len(line_with_end),
                    number=number,
                    title=title,
                )
            )
        offset += len(line_with_end)
    return headings


def _parse_heading(line: str) -> tuple[int | None, str] | None:
    if not line or len(line) > MAX_HEADING_LENGTH:
        return None

    chinese_match = _CHINESE_HEADING.fullmatch(line)
    if chinese_match:
        if not _rest_is_title(chinese_match.group("rest"), _CHINESE_TITLE_SEPARATORS):
            return None
        number = _parse_chinese_or_arabic_number(chinese_match.group("number"))
        return (number, line) if number > 0 else None

    chinese_special = _CHINESE_SPECIAL_HEADING.fullmatch(line)
    if chinese_special and _rest_is_title(
        chinese_special.group("rest"), _CHINESE_TITLE_SEPARATORS
    ):
        return None, line

    english_match = _ENGLISH_HEADING.fullmatch(line)
    if english_match:
        if not _rest_is_title(english_match.group("rest"), _ENGLISH_TITLE_SEPARATORS):
            return None
        number = _parse_english_number(english_match.group("number"))
        return (number, line) if number > 0 else None

    english_special = _ENGLISH_SPECIAL_HEADING.fullmatch(line)
    if english_special and _rest_is_title(english_special.group("rest"), _ENGLISH_TITLE_SEPARATORS):
        return None, line
    return None


def _rest_is_title(rest: str, separators: set[str]) -> bool:
    return not rest or rest[0].isspace() or rest[0] in separators


def _parse_chinese_or_arabic_number(value: str) -> int:
    if value.isascii() and value.isdigit():
        return int(value)
    if all(character in _CHINESE_DIGITS for character in value):
        return int("".join(str(_CHINESE_DIGITS[character]) for character in value))

    total = 0
    pending_digit = 0
    for character in value:
        if character in _CHINESE_DIGITS:
            pending_digit = _CHINESE_DIGITS[character]
        elif character in _CHINESE_UNITS:
            total += (pending_digit or 1) * _CHINESE_UNITS[character]
            pending_digit = 0
        else:
            return 0
    return total + pending_digit


def _parse_english_number(value: str) -> int:
    if value.isdigit():
        return int(value)
    roman = value.upper()
    total = 0
    previous = 0
    for character in reversed(roman):
        current = _ROMAN_VALUES.get(character, 0)
        if current < previous:
            total -= current
        else:
            total += current
            previous = current
    return total


def _chapters_from_headings(
    text: str, headings: list[_Heading]
) -> tuple[list[ParsedChapter], list[str]]:
    warnings: list[str] = []
    declared_numbers = [heading.number for heading in headings]
    use_declared_numbers = _declared_numbers_are_increasing(declared_numbers)
    if not use_declared_numbers:
        warnings.append("chapter_numbers_renumbered")

    preamble = text[: headings[0].start].strip()
    if preamble:
        warnings.append("preamble_attached_to_first_chapter")

    chapters: list[ParsedChapter] = []
    for index, heading in enumerate(headings):
        end = headings[index + 1].start if index + 1 < len(headings) else len(text)
        body = text[heading.content_start : end].strip()
        if index == 0 and preamble:
            body = f"{preamble}\n\n{body}".strip()
        if not body:
            warnings.append(f"empty_chapter_skipped:{heading.number}")
            continue
        chapters.append(
            ParsedChapter(
                chapter_number=(
                    heading.number
                    if use_declared_numbers and heading.number is not None
                    else len(chapters) + 1
                ),
                title=heading.title,
                raw_text=body,
            )
        )
    return chapters, warnings


def _declared_numbers_are_increasing(numbers: list[int | None]) -> bool:
    declared: list[int] = []
    for number in numbers:
        if number is None or number <= 0:
            return False
        declared.append(number)
    if len(set(declared)) != len(declared):
        return False
    pairs = zip(declared, declared[1:], strict=False)
    return all(current > previous for previous, current in pairs)


def _chunk_text(text: str, chunk_size: int) -> list[str]:
    remaining = text.strip()
    chunks: list[str] = []
    while len(remaining) > chunk_size:
        boundary = remaining.rfind("\n", 0, chunk_size + 1)
        if boundary < chunk_size // 2:
            boundary = remaining.rfind(" ", 0, chunk_size + 1)
        if boundary < chunk_size // 2:
            boundary = chunk_size
        chunk = remaining[:boundary].strip()
        if chunk:
            chunks.append(chunk)
        remaining = remaining[boundary:].strip()
    if remaining:
        chunks.append(remaining)
    return chunks


def _epub_documents(book: Any) -> list[tuple[str, str]]:
    documents: list[tuple[str, str]] = []
    for spine_entry in book.spine:
        item_id = spine_entry[0]
        item = book.get_item_with_id(item_id)
        if item is None or isinstance(item, epub.EpubNav) or item.get_type() != ITEM_DOCUMENT:
            continue
        soup = BeautifulSoup(item.get_content(), "html.parser")
        for unwanted in soup(["script", "style"]):
            unwanted.decompose()
        text = re.sub(r"\n{3,}", "\n\n", soup.get_text("\n", strip=True)).strip()
        if not text:
            continue
        heading = soup.find(["h1", "h2", "h3"])
        document_title = (
            heading.get_text(" ", strip=True)
            if heading is not None
            else Path(str(item.get_name())).stem
        )
        documents.append((document_title or f"Section {len(documents) + 1}", text))
    return documents


def _epub_metadata(book: Any, field: str) -> str | None:
    values = book.get_metadata("DC", field)
    if not values:
        return None
    value = str(values[0][0]).strip()
    return value or None


def _book_title(preferred: str | None, fallback: str) -> str:
    return (preferred or fallback).strip() or "Untitled"


def _optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None
