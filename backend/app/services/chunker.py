import re


def _split_units(text: str, max_words: int) -> list[str]:
    units = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        if not para:
            continue
        if len(para.split()) <= max_words:
            units.append(para)
        else:
            units.extend(s for s in re.split(r"(?<=[.!?])\s+", para) if s)
    return units


def chunk_pages(pages: list[tuple[int, str]], max_words: int = 200, overlap_units: int = 1):
    chunks = []
    for page_no, text in pages:
        current: list[str] = []
        for unit in _split_units(text, max_words):
            if current and len(" ".join(current + [unit]).split()) > max_words:
                chunks.append({"text": " ".join(current), "page": page_no})
                current = current[-overlap_units:] if overlap_units else []
            current.append(unit)
        if current:
            chunks.append({"text": " ".join(current), "page": page_no})
    return chunks