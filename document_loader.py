"""Load text out of .txt, .md, .pdf, and .docx files, and split it into chunks."""

import os
from pypdf import PdfReader
from docx import Document as DocxDocument


def load_document(filepath: str) -> str:
    """Extract raw text from a file, dispatching on its extension."""
    ext = os.path.splitext(filepath)[1].lower()

    if ext in (".txt", ".md"):
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    if ext == ".pdf":
        reader = PdfReader(filepath)
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)

    if ext == ".docx":
        doc = DocxDocument(filepath)
        return "\n".join(p.text for p in doc.paragraphs)

    raise ValueError(f"Unsupported file type: {ext}")


def chunk_text(text: str, chunk_size: int = 1200, overlap: int = 200) -> list[str]:
    """
    Split text into overlapping chunks.

    The overlap matters: if a sentence describing "what needs to change" gets
    cut exactly in half between two chunks, the LLM loses that idea. Overlap
    means each chunk carries a bit of its neighbor's context.
    """
    text = text.strip()
    if not text:
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap

    return chunks


def strip_boilerplate(text: str) -> str:
    """
    Remove the recurring letter formatting shared by almost every circular
    (recipient line, salutation, closing/signature block) before it gets
    embedded for search. This text is real but identical or near-identical
    across most circulars — left in, it can dominate a short document's
    embedding and make genuinely different circulars look similar to each
    other. The original, untouched text is still what's shown to the user
    and the LLM elsewhere; this cleaned version is only used to make
    retrieval more precise.
    """
    import re

    # Signature blocks ("Yours sincerely," / "Yours faithfully," followed by
    # a name/title) carry no topical content — cut everything from there on.
    text = re.split(r"\byours\s+(?:sincerely|faithfully|truly)\b", text, flags=re.IGNORECASE)[0]

    skip_line_patterns = [
        r"^\s*the\s+presidents?\s*/?\s*ce[o0]s?\b",
        r"^\s*dear\s+sir\s*/?\s*madam\b",
        r"^\s*dear\s+sirs?\b",
    ]

    cleaned_lines = [
        line for line in text.splitlines()
        if not any(re.match(p, line, re.IGNORECASE) for p in skip_line_patterns)
    ]
    return "\n".join(cleaned_lines).strip()