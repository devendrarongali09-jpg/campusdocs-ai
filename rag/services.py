
from pathlib import Path
from pypdf import PdfReader


def extract_document_pages(file_path):
    """
    Extract text from PDF and TXT documents.
    Returns a list containing page numbers and extracted text.
    """

    path = Path(file_path)
    extension = path.suffix.lower()

    pages = []

    if extension == ".pdf":
        reader = PdfReader(str(path))

        if reader.is_encrypted:
            raise ValueError("Password-protected PDFs are not supported.")

        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""

            if text.strip():
                pages.append({
                    "page_number": page_number,
                    "text": text.strip()
                })

    elif extension == ".txt":
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            text = path.read_text(encoding="cp1252")

        if text.strip():
            pages.append({
                "page_number": 1,
                "text": text.strip()
            })

    else:
        raise ValueError("Only PDF and TXT files are supported.")

    if not pages:
        raise ValueError(
            "No readable text was found. "
            "The PDF may be scanned or the document may be empty."
        )

    return pages


def split_into_chunks(text, chunk_size=1000, overlap=150):
    """
    Split text into smaller overlapping sections.
    """

    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("Invalid chunk size or overlap.")

    text = " ".join(text.split())

    chunks = []
    start = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))

        if end < len(text):
            boundary = text.rfind(" ", start, end)

            if boundary > start + chunk_size // 2:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = max(end - overlap, start + 1)

    return chunks


def build_document_chunks(pages):
    """
    Create chunks while preserving original page references.
    """

    all_chunks = []

    for page in pages:

        chunks = split_into_chunks(page["text"])

        for chunk in chunks:
            all_chunks.append({
                "chunk_index": len(all_chunks),
                "page_number": page["page_number"],
                "text": chunk
            })

    return all_chunks
