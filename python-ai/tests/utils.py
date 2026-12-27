"""Builders for upload fixtures used in tests (PDF, DOCX, TXT)."""
from __future__ import annotations

import io
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DOCS_DIR = DATA_DIR / "docs"


def sample_markdown(name: str) -> str:
    return (DOCS_DIR / name).read_text(encoding="utf-8")


def markdown_to_lines(markdown: str) -> list[str]:
    lines: list[str] = []
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            lines.append(line[3:].strip())
        elif line.startswith("# "):
            lines.append(line[2:].strip())
        else:
            lines.extend(
                part.strip()
                for part in re.split(r"(?<=[.!?])\s+", line)
                if part.strip()
            )
    return lines


def plain_text(markdown: str) -> bytes:
    return "\n".join(markdown_to_lines(markdown)).encode("utf-8")


def make_deck_pdf(slides: list[list[str]]) -> bytes:
    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    font_number = 3
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        font_number: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    kids: list[int] = []
    next_number = 4
    for slide in slides:
        ops = ["BT", "/F1 12 Tf", "72 750 Td"]
        for index, line in enumerate(slide):
            if index:
                ops.append("0 -16 Td")
            ops.append(f"({escape(line)}) Tj")
        ops.append("ET")
        stream = "\n".join(ops).encode("latin-1", errors="replace")
        content_number = next_number
        page_number = next_number + 1
        next_number += 2
        objects[content_number] = (
            b"<< /Length "
            + str(len(stream)).encode()
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        )
        objects[page_number] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_number} 0 R "
            f"/Resources << /Font << /F1 {font_number} 0 R >> >> >>"
        ).encode()
        kids.append(page_number)
    kids_refs = " ".join(f"{number} 0 R" for number in kids)
    objects[2] = (
        f"<< /Type /Pages /Kids [{kids_refs}] /Count {len(kids)} >>"
    ).encode()

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number in range(1, next_number):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {next_number}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {next_number} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


def make_pdf(lines: list[str]) -> bytes:
    return make_deck_pdf([lines])


def make_docx(markdown: str) -> bytes:
    from docx import Document as DocxDocument

    document = DocxDocument()
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            document.add_paragraph(line[3:].strip(), style="Heading 1")
        elif line.startswith("# "):
            document.add_paragraph(line[2:].strip(), style="Title")
        else:
            document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
