
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI


# Load environment variables from project root.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

EMBEDDING_MODEL = "embeddinggemma-2"
EMBEDDING_DIMENSION = 768
BATCH_SIZE = 32


def get_embedding_client():
    """Create a Sarvam-compatible embeddings client."""

    api_key = os.getenv("SARVAM_API_KEY", "").strip()

    if not api_key:
        raise RuntimeError(
            "SARVAM_API_KEY is missing. "
            "Configure it in the project .env file."
        )

    return OpenAI(
        api_key=api_key,
        base_url="https://api.sarvam.ai/v2",
        timeout=45.0,
        max_retries=2,
    )


def _embed_batch(texts):
    """Generate embeddings for a batch of prefixed texts."""

    if not texts:
        return []

    client = get_embedding_client()

    response = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=texts,
        encoding_format="float",
    )

    results = sorted(
        response.data,
        key=lambda item: item.index
    )

    vectors = [item.embedding for item in results]

    if len(vectors) != len(texts):
        raise RuntimeError("Embedding response count mismatch.")

    for vector in vectors:
        if len(vector) != EMBEDDING_DIMENSION:
            raise RuntimeError(
                "Unexpected embedding dimension."
            )

    return vectors



def embed_documents(chunks, document_title=None):
    """
    Generate Sarvam embeddings for document chunks.

    Supports both:
    - Dictionary chunks containing text and page metadata
    - Plain text strings
    """

    if not chunks:
        return []

    title = document_title or "none"
    prepared_texts = []

    for chunk in chunks:

        # Handle dictionaries returned by build_document_chunks().
        if isinstance(chunk, dict):
            text = chunk.get("text", "")

        # Also support plain text strings.
        elif isinstance(chunk, str):
            text = chunk

        else:
            raise ValueError(
                "Each chunk must be a dictionary or string."
            )

        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                "Document chunks cannot be empty."
            )

        prepared_texts.append(
            f"title: {title} | text: {text.strip()}"
        )

    all_vectors = []

    for start in range(0, len(prepared_texts), BATCH_SIZE):

        batch = prepared_texts[
            start:start + BATCH_SIZE
        ]

        vectors = _embed_batch(batch)
        all_vectors.extend(vectors)

    return all_vectors



def embed_query(question):
    """Generate an embedding for a user's search question."""

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    prepared_question = (
        f"task: search result | query: {question.strip()}"
    )

    vectors = _embed_batch([prepared_question])

    return vectors[0]
