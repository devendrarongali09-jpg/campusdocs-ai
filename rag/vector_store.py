
from functools import lru_cache
from pathlib import Path
import math

import chromadb


BASE_DIR = Path(__file__).resolve().parent.parent
CHROMA_PATH = BASE_DIR / "chroma_db"

# Separate collections prevent mixing incompatible vector spaces.
COLLECTIONS = {
    "offline": "campusdocs_offline_chunks",
    "sarvam": "campusdocs_sarvam_chunks",
}

VECTOR_DIMENSION = 768


@lru_cache(maxsize=2)
def get_collection(mode="offline"):
    """Open the persistent collection for the selected mode."""

    if mode not in COLLECTIONS:
        raise ValueError("Invalid vector mode.")

    CHROMA_PATH.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(
        path=str(CHROMA_PATH)
    )

    return client.get_or_create_collection(
        name=COLLECTIONS[mode],
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )


def store_document_chunks(
    document_id,
    document_title,
    chunks,
    embeddings,
    mode="offline",
):
    """Store chunks, vectors and source metadata."""

    if len(chunks) != len(embeddings):
        raise ValueError("Chunks and embeddings must match.")

    if not chunks:
        return 0

    ids = []
    documents = []
    metadatas = []

    for chunk, embedding in zip(chunks, embeddings):

        text = chunk.get("text", "").strip()

        if not text:
            raise ValueError("Empty document chunk.")

        if len(embedding) != VECTOR_DIMENSION:
            raise ValueError("Incorrect vector dimension.")

        if not all(
            math.isfinite(float(value)) for value in embedding
        ):
            raise ValueError("Vector contains an invalid value.")

        chunk_index = int(chunk["chunk_index"])

        ids.append(
            f"doc_{document_id}_chunk_{chunk_index}"
        )

        documents.append(text)

        metadatas.append({
            "document_id": int(document_id),
            "document_title": str(document_title)[:500],
            "page_number": int(chunk["page_number"]),
            "chunk_index": chunk_index,
        })

    collection = get_collection(mode)

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )

    return len(ids)


def search_similar_chunks(
    query_embedding,
    n_results=5,
    mode="offline",
):
    """Find the most relevant chunks using cosine distance."""

    if len(query_embedding) != VECTOR_DIMENSION:
        raise ValueError("Incorrect query vector dimension.")

    if n_results < 1:
        raise ValueError("n_results must be positive.")

    if not all(
        math.isfinite(float(value)) for value in query_embedding
    ):
        raise ValueError("Query vector contains an invalid value.")

    collection = get_collection(mode)

    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(n_results, total_chunks),
        include=["documents", "metadatas", "distances"],
    )

    matches = []

    for chunk_id, text, metadata, distance in zip(
        result["ids"][0],
        result["documents"][0],
        result["metadatas"][0],
        result["distances"][0],
    ):
        matches.append({
            "chunk_id": chunk_id,
            "text": text,
            "document_id": metadata["document_id"],
            "document_title": metadata["document_title"],
            "page_number": metadata["page_number"],
            "chunk_index": metadata["chunk_index"],
            "distance": distance,
            "similarity": 1.0 - distance,
        })

    return matches


def delete_document_chunks(document_id, mode="offline"):
    """Delete all indexed chunks belonging to a document."""

    collection = get_collection(mode)

    collection.delete(
        where={"document_id": int(document_id)}
    )


def get_stored_chunk_count(mode="offline"):
    """Get the total number of stored chunks."""

    return get_collection(mode).count()
