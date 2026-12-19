"""Document intake: validation, PDF extraction with page numbers, normalization, chunking."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from lunara.config import Settings
from lunara.errors import DocumentError

PDF_MAGIC = b"%PDF-"


@dataclass
class PageText:
    page_no: int  # 1-based, as shown to the user
    text: str


@dataclass
class Chunk:
    index: int
    page_start: int | None  # None for pasted text
    page_end: int | None
    text: str


@dataclass
class ExtractedDocument:
    pages: list[PageText]
    page_count: int
    char_count: int
    chunks: list[Chunk] = field(default_factory=list)


def normalize_text(raw: str) -> str:
    """Unicode-normalize, unify line endings, drop control chars, collapse spacing.

    Paragraph breaks are kept; soft line wraps inside a paragraph are joined.
    The normalized text is what gets stored, displayed and matched against quotes.
    """
    text = unicodedata.normalize("NFKC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = text.replace("­", "")  # soft hyphen
    text = re.sub(r"-\n(?=[a-z])", "", text)  # de-hyphenate line wraps
    paragraphs = re.split(r"\n\s*\n", text)
    cleaned = []
    for para in paragraphs:
        para = re.sub(r"[ \t]+", " ", para)
        para = re.sub(r"\s*\n\s*", " ", para).strip()
        if para:
            cleaned.append(para)
    return "\n\n".join(cleaned)


def validate_upload(data: bytes, file_name: str, settings: Settings) -> None:
    if not data:
        raise DocumentError("The file is empty.")
    size_mb = len(data) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise DocumentError(
            f"This file is {size_mb:.1f} MB. The limit is {settings.max_upload_mb} MB. "
            "Try splitting the document into smaller parts."
        )
    if not file_name.lower().endswith(".pdf"):
        raise DocumentError("Unsupported file type. Please upload a PDF (.pdf) or paste text instead.")
    if not data.startswith(PDF_MAGIC):
        raise DocumentError("This does not look like a valid PDF. The file header is missing or corrupted.")


def extract_pdf(data: bytes, settings: Settings) -> ExtractedDocument:
    """Extract text per page with PyMuPDF. Raises DocumentError with a clear reason on failure."""
    try:
        import pymupdf  # PyMuPDF
    except ImportError as exc:  # pragma: no cover - dependency missing
        raise DocumentError("PDF support is not installed on this server.", detail=str(exc)) from exc

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentError(
            "The PDF could not be opened. It may be corrupted or invalid.", detail=str(exc)
        ) from exc

    try:
        if doc.needs_pass or doc.is_encrypted:
            raise DocumentError(
                "This PDF is password-protected. Remove the password and upload it again."
            )
        page_count = doc.page_count
        if page_count == 0:
            raise DocumentError("The PDF has no pages.")
        if page_count > settings.max_pages:
            raise DocumentError(
                f"This PDF has {page_count} pages. The limit is {settings.max_pages} pages."
            )

        pages: list[PageText] = []
        pages_with_text = 0
        for i in range(page_count):
            try:
                raw = doc[i].get_text("text")
            except Exception as exc:
                raise DocumentError(
                    f"Text extraction failed on page {i + 1}.", detail=str(exc)
                ) from exc
            text = normalize_text(raw)
            if text:
                pages_with_text += 1
            pages.append(PageText(page_no=i + 1, text=text))
    finally:
        doc.close()

    total_chars = sum(len(p.text) for p in pages)
    if total_chars < 40 or pages_with_text == 0:
        raise DocumentError(
            "No selectable text was found in this PDF. It is probably a scanned document or image. "
            "OCR (optical character recognition) is needed before LUNARA can read it. "
            "You can run OCR with a tool such as OCRmyPDF and upload the result."
        )
    if total_chars > settings.max_text_chars:
        raise DocumentError("This document has too much text for one workspace. Try a smaller section.")

    return ExtractedDocument(pages=pages, page_count=page_count, char_count=total_chars)


def text_to_pages(raw_text: str, settings: Settings) -> ExtractedDocument:
    """Pasted text is treated as a single un-paged document (no page references)."""
    text = normalize_text(raw_text)
    if len(text) < 40:
        raise DocumentError("Pasted text is too short. Please paste at least a few sentences.")
    if len(text) > settings.max_text_chars:
        raise DocumentError("Pasted text is too long. Please paste a smaller section.")
    return ExtractedDocument(
        pages=[PageText(page_no=0, text=text)], page_count=0, char_count=len(text)
    )


def chunk_document(doc: ExtractedDocument, settings: Settings) -> list[Chunk]:
    """Split each page (or the pasted text) into overlapping chunks.

    Chunks never span two pages, so every chunk has an exact page reference.
    """
    chunks: list[Chunk] = []
    size, overlap = settings.chunk_chars, settings.chunk_overlap
    for page in doc.pages:
        is_paged = page.page_no > 0
        for piece in _split_text(page.text, size, overlap):
            chunks.append(
                Chunk(
                    index=len(chunks),
                    page_start=page.page_no if is_paged else None,
                    page_end=page.page_no if is_paged else None,
                    text=piece,
                )
            )
    doc.chunks = chunks
    return chunks


def _split_text(text: str, size: int, overlap: int) -> list[str]:
    if len(text) <= size:
        return [text]
    pieces: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # prefer to break at a sentence or word boundary inside the window
            window = text[start:end]
            cut = max(window.rfind(". "), window.rfind("? "), window.rfind("! "))
            if cut < size * 0.5:
                cut = window.rfind(" ")
            if cut > size * 0.5:
                end = start + cut + 1
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return pieces
