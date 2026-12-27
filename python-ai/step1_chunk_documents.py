"""Step 1: parse the fixed-pattern documents and split them into sentence chunks.

Expected document pattern:
    # Document Title
    ## Section Heading
    Paragraph sentences...
"""
from __future__ import annotations

import re

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_SPLIT.split(text) if part.strip()]
