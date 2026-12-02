from io import BytesIO

from pypdf import PdfReader

ALLOWED = {"pdf", "txt", "md"}


def parse(filename: str, data: bytes) -> list[tuple[int, str]]:
    """Return a list of (page_number, text)."""
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        reader = PdfReader(BytesIO(data))
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    if ext in ("txt", "md"):
        return [(1, data.decode("utf-8", errors="ignore"))]
    raise ValueError(f"Unsupported file type: {ext}")