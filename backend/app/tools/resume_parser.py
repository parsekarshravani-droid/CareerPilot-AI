"""Resume text extraction for PDF (PyMuPDF) and DOCX (python-docx).

Only text is extracted; embedded macros, links and images are ignored. The
output is treated as untrusted data everywhere downstream.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..utils.errors import ApiError

MAX_TEXT_CHARS = 60_000


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()[:MAX_TEXT_CHARS]


def extract_text_from_pdf(path: str) -> str:
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise ApiError("PDF support is not installed on the server", 500) from exc

    try:
        with fitz.open(path) as document:
            pages = [page.get_text("text") for page in document]
    except Exception as exc:
        raise ApiError("Could not read this PDF. It may be corrupted.", 400) from exc

    text = _clean("\n".join(pages))
    if len(text) < 40:
        raise ApiError(
            "No selectable text found. Please upload a text-based PDF "
            "(scanned images need OCR first).",
            422,
        )
    return text


def extract_text_from_docx(path: str) -> str:
    try:
        import docx  # python-docx
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise ApiError("DOCX support is not installed on the server", 500) from exc

    try:
        document = docx.Document(path)
    except Exception as exc:
        raise ApiError("Could not read this DOCX. It may be corrupted.", 400) from exc

    chunks = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            chunks.append(" | ".join(cell.text for cell in row.cells))

    text = _clean("\n".join(chunks))
    if len(text) < 40:
        raise ApiError("No readable text found in this DOCX file.", 422)
    return text


def extract_text(path: str) -> str:
    """Dispatch on extension; raise ApiError for unsupported documents."""
    suffix = Path(path).suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(path)
    if suffix == ".docx":
        return extract_text_from_docx(path)
    raise ApiError("Only PDF and DOCX resumes are supported", 415)


SECTION_ALIASES = {
    "summary": {"summary", "professional summary", "profile", "objective", "career objective", "about"},
    "education": {"education", "academic background", "academics", "qualifications", "education details"},
    "experience": {"experience", "work experience", "professional experience", "employment", "internship", "internships", "work history"},
    "projects": {"projects", "academic projects", "personal projects", "project experience", "key projects"},
    "skills": {"skills", "technical skills", "core competencies", "technical proficiencies", "technologies"},
    "certifications": {"certifications", "certificates", "licenses", "courses", "certification"},
    "achievements": {"achievements", "awards", "accomplishments", "honors"},
}


def split_sections(text: str) -> dict[str, str]:
    """Split resume text into known sections using heading lines."""
    lines = text.split("\n")
    sections: dict[str, list[str]] = {"_header": []}
    lookup = {
        alias: key for key, aliases in SECTION_ALIASES.items() for alias in aliases
    }
    current = "_header"
    for line in lines:
        candidate = line.strip().lower().strip(":").strip()
        is_heading = (
            candidate in lookup
            or (len(candidate) <= 40 and candidate.endswith(":") and candidate[:-1] in lookup)
        )
        if is_heading:
            current = lookup[candidate.rstrip(":")]
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {key: "\n".join(value).strip() for key, value in sections.items()}
