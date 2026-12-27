"""Convert an uploaded study document (PDF / DOCX / MD / TXT) into the
fixed-pattern markdown structure the quiz pipeline expects:

    # Document Title
    ## Section Heading
    Paragraph sentences...

PDF and plain-text files are converted heuristically: the first line becomes
the title and short title-case lines become section headings. Markdown files
already in the fixed pattern are parsed directly.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

from .errors import DocumentError

ALLOWED_EXTENSIONS = {".pdf", ".md", ".markdown", ".txt", ".docx"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TITLE_CHARS = 100
MAX_TITLE_WORDS = 16

SMALL_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into",
    "of", "on", "or", "the", "to", "with",
}
NON_HEADING_PREFIX = re.compile(
    r"^(?:figure|fig\.?|table|source|references|bibliography)\b", re.IGNORECASE
)
PAGE_NUMBER = re.compile(
    r"^(?:page\s*)?\d{1,4}(?:\s*(?:/|of)\s*(?:page\s*)?\d{1,4})?$",
    re.IGNORECASE,
)
PAGE_MARKER = re.compile(
    r"\b(?:page|pg\.?)\s*\d{1,4}(?:\s*(?:/|of)\s*\d{1,4})?\b",
    re.IGNORECASE,
)
REFERENCE_MARKER = re.compile(
    r"^(?:references?|bibliography|copyright|confidential|draft|www\.|https?://)",
    re.IGNORECASE,
)
BULLET_PREFIX = re.compile(r"^(?:[\u2022\-\*\u2013\u2014])\s+")


def parse_markdown(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Same rules as step1_chunk_documents.read_document, from a string."""
    title = ""
    section = ""
    paragraphs: list[tuple[str, str]] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            paragraphs.append((section, " ".join(buffer)))
            buffer.clear()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if line.startswith("## "):
            flush()
            section = line[3:].strip()
        elif line.startswith("# "):
            title = line[2:].strip()
        else:
            buffer.append(line)
    flush()
    return title, paragraphs


def looks_like_heading(line: str) -> bool:
    words = line.split()
    if not (1 <= len(words) <= 8) or len(line) > 70:
        return False
    if line.rstrip()[-1] in ".!?,;:":
        return False
    if NON_HEADING_PREFIX.match(line):
        return False
    significant = [
        word
        for word in words
        if re.search(r"[A-Za-z]", word)
        and re.sub(r"[^A-Za-z]", "", word).lower() not in SMALL_WORDS
    ]
    if not significant:
        return False
    capitalized = sum(
        1 for word in significant if re.sub(r"[^A-Za-z]", "", word)[:1].isupper()
    )
    return capitalized / len(significant) >= 0.6


def _looks_like_title(line: str) -> bool:
    return len(line) <= MAX_TITLE_CHARS and len(line.split()) <= MAX_TITLE_WORDS


def _clean_line(raw_line: str) -> str:
    line = re.sub(r"\s+", " ", raw_line).strip()
    return BULLET_PREFIX.sub("", line)


def text_to_markdown(raw: str, fallback_title: str = "Document") -> str:
    """Heuristically turn loose extracted text into title + sections + paragraphs."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?<=[A-Za-z])-\n(?=[a-z])", "", text)
    lines = [_clean_line(raw_line) for raw_line in text.splitlines()]
    first_index = next(
        (index for index, line in enumerate(lines) if line and not PAGE_NUMBER.match(line)),
        None,
    )
    if first_index is None:
        return ""
    if _looks_like_title(lines[first_index]):
        title = lines[first_index]
        body = lines[first_index + 1 :]
    else:
        title = fallback_title.strip() or "Document"
        body = lines[first_index:]

    md_lines = [f"# {title}"]
    buffer: list[str] = []

    def flush_paragraph() -> None:
        if buffer:
            md_lines.append(" ".join(buffer))
            md_lines.append("")
            buffer.clear()

    for line in body:
        if (
            not line
            or PAGE_NUMBER.match(line)
            or PAGE_MARKER.fullmatch(line)
            or REFERENCE_MARKER.match(line)
        ):
            flush_paragraph()
        elif looks_like_heading(line):
            flush_paragraph()
            md_lines.append(f"## {line}")
        else:
            buffer.append(line)
    flush_paragraph()

    if len(md_lines) <= 1:
        return ""
    return "\n".join(md_lines)


def _extract_pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            if reader.decrypt("") == 0:
                raise DocumentError(
                    "The PDF is password-protected.", code="invalid_document"
                )
        except DocumentError:
            raise
        except Exception as exc:
            raise DocumentError(
                "The PDF is password-protected.", code="invalid_document"
            ) from exc
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(page for page in pages if page.strip())


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _docx_to_markdown(data: bytes, fallback_title: str) -> str:
    from docx import Document as DocxDocument

    document = DocxDocument(io.BytesIO(data))
    md_lines: list[str] = []
    has_title = False
    for paragraph in document.paragraphs:
        text = re.sub(r"\s+", " ", paragraph.text or "").strip()
        if not text:
            continue
        style = (paragraph.style.name if paragraph.style is not None else "") or ""
        lowered = style.lower()
        if lowered == "title":
            md_lines.append(f"# {text}")
            has_title = True
        elif lowered.startswith("heading"):
            md_lines.append(f"## {text}")
        else:
            md_lines.append(text)
    if not has_title:
        md_lines.insert(0, f"# {fallback_title}")
    return "\n".join(md_lines)


def load_document(filename: str, data: bytes) -> tuple[str, list[tuple[str, str]]]:
    """Return (title, [(section, paragraph), ...]) for an uploaded document."""
    if not data:
        raise DocumentError("The uploaded file is empty.", code="invalid_document")
    if len(data) > MAX_FILE_BYTES:
        raise DocumentError(
            "The uploaded file is too large (maximum 10 MB).",
            status_code=413,
            code="file_too_large",
        )

    path = Path(filename or "document")
    suffix = path.suffix.lower()
    fallback_title = path.stem.strip() or "Document"
    if suffix not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise DocumentError(
            f"Unsupported file type '{suffix or 'unknown'}'. Allowed types: {allowed}.",
            status_code=415,
            code="unsupported_file_type",
        )

    try:
        if suffix == ".docx":
            raw = _docx_to_markdown(data, fallback_title)
        elif suffix == ".pdf":
            raw = text_to_markdown(_extract_pdf_text(data), fallback_title)
        else:
            decoded = _decode_text(data)
            raw = (
                decoded
                if suffix in {".md", ".markdown"}
                else text_to_markdown(decoded, fallback_title)
            )
    except DocumentError:
        raise
    except Exception as exc:
        raise DocumentError(
            f"Could not read the {suffix.lstrip('.')} file. Make sure it is a valid document.",
            code="invalid_document",
        ) from exc

    title, paragraphs = parse_markdown(raw)
    cleaned = [
        (section.strip() or "Document", text.strip())
        for section, text in paragraphs
        if text.strip()
    ]
    if not cleaned:
        if suffix == ".pdf":
            raise DocumentError(
                "No readable text was found in the PDF. Scanned/image-only PDFs are not supported.",
                code="invalid_document",
            )
        raise DocumentError(
            "No readable text was found in the document.", code="invalid_document"
        )
    return title.strip() or fallback_title, cleaned
