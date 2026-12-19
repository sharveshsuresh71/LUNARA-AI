import pymupdf


def make_pdf(pages: list[str]) -> bytes:
    """Build a text PDF with one string per page (real selectable text)."""
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(60, 60, 540, 780), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_blank_pdf(n: int = 1) -> bytes:
    """A PDF with no text layer, mimicking a scanned page."""
    doc = pymupdf.open()
    for _ in range(n):
        doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data
