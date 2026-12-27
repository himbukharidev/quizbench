import pytest

from service.document_loader import (
    load_document,
    parse_markdown,
    text_to_markdown,
)
from service.errors import DocumentError
from tests.utils import make_docx, make_pdf, markdown_to_lines, sample_markdown

SAMPLE_DOCS = [
    "01_intro_to_ml.md",
    "02_linear_regression.md",
    "03_classification_logistic_regression.md",
    "04_clustering_unsupervised.md",
    "05_neural_networks.md",
]


def test_parse_markdown_follows_fixed_pattern():
    title, paragraphs = parse_markdown(
        "# My Title\n## Section One\nFirst sentence. Second sentence.\n\n"
        "## Section Two\nThird sentence."
    )
    assert title == "My Title"
    assert paragraphs == [
        ("Section One", "First sentence. Second sentence."),
        ("Section Two", "Third sentence."),
    ]


def test_sample_documents_parse():
    for name in SAMPLE_DOCS:
        title, paragraphs = load_document(name, sample_markdown(name).encode())
        assert title
        assert len(paragraphs) >= 3


def test_loose_text_title_and_section_heuristics():
    markdown = text_to_markdown(
        "Intro to ML\nWhat Is ML\nMachine learning learns from data. It makes predictions.\n"
    )
    title, paragraphs = parse_markdown(markdown)
    assert title == "Intro to ML"
    assert (
        "What Is ML",
        "Machine learning learns from data. It makes predictions.",
    ) in paragraphs


def test_blank_lines_split_paragraphs_and_bullets_are_stripped():
    markdown = text_to_markdown(
        "Slide Deck Title\n"
        "What Is a Model?\n"
        "- A model learns patterns from data.\n"
        "\n"
        "Training\n"
        "\u2022 Training updates the weights step by step.\n"
        "2\n"
        "\u2022 Regularization keeps weights small.\n"
    )
    title, paragraphs = parse_markdown(markdown)
    assert title == "Slide Deck Title"
    assert paragraphs == [
        ("", "What Is a Model? A model learns patterns from data."),
        ("Training", "Training updates the weights step by step."),
        ("Training", "Regularization keeps weights small."),
    ]


def test_long_first_line_falls_back_to_filename_title():
    long_first = (
        "This is a very long opening line from an exported document that keeps going "
        "well past one hundred characters and should not be used as the document title."
    )
    assert len(long_first) > 100
    raw = f"{long_first}\nSecond sentence is short. Third sentence is here.\n"
    title, paragraphs = load_document("lecture_notes.txt", raw.encode())
    assert title == "lecture_notes"
    combined = " ".join(text for _, text in paragraphs)
    assert long_first in combined


def test_short_first_line_is_used_as_title():
    raw = b"Machine Learning Basics\nIt is a field of study. It builds models.\n"
    title, paragraphs = load_document("notes.txt", raw)
    assert title == "Machine Learning Basics"
    assert paragraphs


def test_pdf_loader_extracts_text_and_title():
    lines = markdown_to_lines(sample_markdown("01_intro_to_ml.md"))
    title, paragraphs = load_document("intro_ml.pdf", make_pdf(lines))
    assert title == "Introduction to Machine Learning"
    assert len(paragraphs) >= 4
    combined = " ".join(text for _, text in paragraphs)
    assert "Machine learning is a branch of artificial intelligence" in combined


def test_docx_loader_extracts_text_and_title():
    title, paragraphs = load_document(
        "neural_networks.docx", make_docx(sample_markdown("05_neural_networks.md"))
    )
    assert title == "Neural Networks Basics"
    assert len(paragraphs) >= 3


def test_markdown_loader_uses_filename_when_title_missing():
    title, paragraphs = load_document(
        "my_notes.md", b"## Section\nSome content sentence here."
    )
    assert title == "my_notes"
    assert paragraphs == [("Section", "Some content sentence here.")]


def test_invalid_documents_raise_document_errors():
    with pytest.raises(DocumentError) as exc:
        load_document("bad.exe", b"MZ...")
    assert exc.value.status_code == 415
    assert exc.value.code == "unsupported_file_type"

    with pytest.raises(DocumentError) as exc:
        load_document("empty.md", b"")
    assert exc.value.code == "invalid_document"

    with pytest.raises(DocumentError) as exc:
        load_document("broken.pdf", b"not a pdf")
    assert exc.value.code == "invalid_document"

    with pytest.raises(DocumentError) as exc:
        load_document("whitespace.md", b"   \n\n  ")
    assert exc.value.code == "invalid_document"
