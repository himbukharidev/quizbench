"""Step 1: parse the fixed-pattern documents and split them into sentence chunks.

Expected document pattern:
    # Document Title
    ## Section Heading
    Paragraph sentences...
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS_DIR = ROOT / "data" / "docs"
OUT_PATH = ROOT / "data" / "chunks.csv"

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def read_document(path: Path):
    title = ""
    section = ""
    paragraphs: list[tuple[str, str]] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            paragraphs.append((section, " ".join(buffer)))
            buffer.clear()

    for raw_line in path.read_text(encoding="utf-8").splitlines():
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


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_SPLIT.split(text) if part.strip()]


def main() -> None:
    rows: list[dict[str, object]] = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        title, paragraphs = read_document(path)
        chunk_id = 0
        for section, text in paragraphs:
            for sentence in split_sentences(text):
                chunk_id += 1
                rows.append(
                    {
                        "doc_id": path.stem,
                        "doc_title": title,
                        "section": section,
                        "chunk_id": chunk_id,
                        "text": sentence,
                        "word_count": len(sentence.split()),
                    }
                )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    docs = {row["doc_id"] for row in rows}
    lengths = [int(row["word_count"]) for row in rows]
    print(f"documents : {len(docs)}")
    print(f"chunks    : {len(rows)}")
    print(f"words/chunk: min={min(lengths)} max={max(lengths)} avg={sum(lengths) / len(lengths):.1f}")
    print(f"saved     : {OUT_PATH}")
    print("\nsample chunks:")
    for row in rows[:5]:
        print(f"  [{row['doc_id']} / {row['section']}] {row['text']}")


if __name__ == "__main__":
    main()
