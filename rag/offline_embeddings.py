
import re
import math


# Keep the same vector dimension as our planned
# Sarvam embedding integration.
VECTOR_DIMENSION = 768


def _hash_feature(feature):
    """
    Generate a stable feature index using FNV-1a hashing.
    No network or external model download is required.
    """

    value = 2166136261

    for byte in feature.encode("utf-8"):
        value ^= byte
        value = (value * 16777619) & 0xffffffff

    return value % VECTOR_DIMENSION


def _vectorize(text):
    """Convert text into a normalized lexical feature vector."""

    tokens = re.findall(r"[a-z0-9]+", text.lower())

    if not tokens:
        raise ValueError("Cannot vectorize empty text.")

    # Include single words and consecutive word pairs.
    features = list(tokens)

    features.extend(
        f"{tokens[i]}_{tokens[i + 1]}"
        for i in range(len(tokens) - 1)
    )

    vector = [0.0] * VECTOR_DIMENSION

    for feature in features:
        index = _hash_feature(feature)
        vector[index] += 1.0

    # L2 normalization.
    magnitude = math.sqrt(sum(value * value for value in vector))

    if magnitude == 0:
        raise ValueError("Unable to generate a valid vector.")

    return [value / magnitude for value in vector]


def embed_documents(chunks, document_title=None):
    """Generate offline vectors for document chunks."""

    vectors = []

    for chunk in chunks:
        text = chunk["text"] if isinstance(chunk, dict) else chunk
        vectors.append(_vectorize(text))

    return vectors


def embed_query(question):
    """Generate an offline vector for a user question."""

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    return _vectorize(question)
