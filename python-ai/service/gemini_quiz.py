"""Gemini-powered quiz generation with strict JSON validation."""
from __future__ import annotations

import json
import os
import re
import uuid
from typing import Any


TIERS = ("easy", "medium", "hard")
TARGET_MIX = {"easy": 3, "medium": 4, "hard": 3}


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _valid_quiz(payload: dict[str, Any], title: str) -> dict[str, Any]:
    questions = payload.get("questions")
    if not isinstance(questions, list) or not 9 <= len(questions) <= 10:
        raise ValueError("Gemini must return 9 or 10 questions")

    counts = {tier: 0 for tier in TIERS}
    cleaned: list[dict[str, Any]] = []
    answer_key: dict[str, dict[str, Any]] = {}

    for number, item in enumerate(questions, start=1):
        if not isinstance(item, dict):
            raise ValueError("Invalid question item")
        difficulty = str(item.get("difficulty", "")).lower()
        question = str(item.get("question", "")).strip()
        options = item.get("options")
        correct_index = item.get("correct_index")
        answer = str(item.get("answer", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        source_text = str(item.get("source_text", "")).strip()

        if difficulty not in TIERS:
            raise ValueError("Invalid difficulty")
        if not question or "____" not in question:
            raise ValueError("Question must contain a blank")
        if not isinstance(options, list) or len(options) != 4:
            raise ValueError("Each question needs 4 options")
        options = [str(option).strip() for option in options]
        if any(not option for option in options) or len(set(options)) != 4:
            raise ValueError("Options must be unique and non-empty")
        if not isinstance(correct_index, int) or not 0 <= correct_index <= 3:
            raise ValueError("Invalid correct index")
        if options[correct_index].lower() != answer.lower():
            raise ValueError("Answer does not match the correct option")

        question_id = f"Q{number:02d}"
        counts[difficulty] += 1
        cleaned.append(
            {
                "question_id": question_id,
                "difficulty": difficulty,
                "question": question,
                "options": options,
            }
        )
        answer_key[question_id] = {
            "correct_index": correct_index,
            "answer": answer,
            "source_text": source_text,
            "explanation": explanation,
        }

    if len(questions) == 10:
        if counts != TARGET_MIX:
            raise ValueError("Gemini quiz must have 3 easy, 4 medium, and 3 hard questions")

    return {
        "document_id": str(uuid.uuid4()),
        "title": title,
        "question_count": len(cleaned),
        "difficulty_mix": counts,
        "questions": cleaned,
        "answer_key": answer_key,
    }


def generate_gemini_quiz(title: str, paragraphs: list[tuple[str, str]], seed: int | None = None) -> dict[str, Any] | None:
    """Generate a 10-question quiz with Gemini. Returns None when Gemini is unavailable."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return None

    source = "\n\n".join(
        f"SECTION: {section}\n{text}" for section, text in paragraphs
    )
    source = source[:120_000]

    prompt = f"""
Create an accurate study quiz from the document below.

Rules:
- Use only facts from the document.
- Return 10 questions when the document is long enough; otherwise return 9 maximum.
- For 10 questions, use exactly 3 easy, 4 medium, and 3 hard.
- Each question must be a clear cloze question containing exactly one "_____" blank.
- Provide exactly 4 unique options.
- Include the answer, answer index (0-3), source text, and a short explanation.
- Do not include markdown or code fences.
- Return valid JSON only.

JSON shape:
{{
  "questions": [
    {{
      "difficulty": "easy|medium|hard",
      "question": "Text with _____ blank",
      "options": ["...", "...", "...", "..."],
      "correct_index": 0,
      "answer": "exact matching option",
      "source_text": "short quote from document",
      "explanation": "short explanation"
    }}
  ]
}}

Document title: {title}
Document content:
{source}
"""

    try:
        from google import genai

        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config={
                "temperature": 0.2,
                "response_mime_type": "application/json",
            },
        )
        payload = _extract_json(response.text or "")
        return _valid_quiz(payload, title)
    except Exception:
        return None
