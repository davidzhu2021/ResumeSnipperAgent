import io
from pathlib import Path


def parse_resume(source: str | bytes | Path) -> str:
    """Parse a resume from a file path, raw text string, or PDF bytes.

    Returns plain text suitable for passing into AgentState.resume_text.
    """
    if isinstance(source, Path) or (isinstance(source, str) and Path(source).exists()):
        path = Path(source)
        if path.suffix.lower() == ".pdf":
            return _parse_pdf_file(path)
        return path.read_text(encoding="utf-8")

    if isinstance(source, bytes):
        return _parse_pdf_bytes(source)

    # Treat as raw text
    return source.strip()


def _parse_pdf_file(path: Path) -> str:
    import pdfplumber

    text_parts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts).strip()


def _parse_pdf_bytes(data: bytes) -> str:
    import pdfplumber

    text_parts = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts).strip()
