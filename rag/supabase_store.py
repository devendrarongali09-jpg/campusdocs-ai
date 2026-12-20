
import math
import uuid

from pathlib import Path
from datetime import datetime, timezone

from rag.supabase_client import (
    get_supabase_client,
    get_storage_bucket_name,
)


DOCUMENT_TABLE = "campusdocs_documents"
CHUNK_TABLE = "campusdocs_chunks"

VECTOR_DIMENSION = 768
UPLOAD_BATCH_SIZE = 50

ALLOWED_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
}


def upload_document(local_path, title=None, storage_key=None):
    """
    Upload a PDF/TXT file to private Supabase Storage
    and create its document metadata record.

    storage_key provides a stable path for repeatable migration.
    """

    path = Path(local_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Document not found: {path}"
        )

    extension = path.suffix.lower()

    if extension not in ALLOWED_MIME_TYPES:
        raise ValueError(
            "Only PDF and TXT documents are supported."
        )

    mime_type = ALLOWED_MIME_TYPES[extension]
    file_size = path.stat().st_size

    if file_size <= 0:
        raise ValueError("Cannot upload an empty document.")

    if file_size > 10 * 1024 * 1024:
        raise ValueError("Document exceeds the 10 MB limit.")

    document_title = (title or path.name)[:255]

    # Generate a stable or unique storage path.
    if storage_key:
        safe_key = "".join(
            character
            for character in str(storage_key)
            if character.isalnum() or character in "-_"
        )

        if not safe_key:
            raise ValueError("Invalid storage key.")

        storage_path = (
            f"documents/{safe_key}/{path.name}"
        )
    else:
        storage_path = (
            f"documents/{uuid.uuid4().hex}/{path.name}"
        )

    client = get_supabase_client()

    uploaded = False

    try:
        # Upload original document to private Storage.
        with path.open("rb") as file_handle:
            client.storage.from_(
                get_storage_bucket_name()
            ).upload(
                path=storage_path,
                file=file_handle,
                file_options={
                    "content-type": mime_type,
                    "upsert": "false",
                    "cache-control": "3600",
                },
            )

        uploaded = True

        # Create persistent document metadata.
        response = (
            client.table(DOCUMENT_TABLE)
            .insert({
                "title": document_title,
                "storage_path": storage_path,
                "mime_type": mime_type,
                "file_size": file_size,
                "status": "uploaded",
                "chunk_count": 0,
            })
            .execute()
        )

        if not response.data:
            raise RuntimeError(
                "Supabase did not return the document record."
            )

        return response.data[0]

    except Exception:
        # Remove uploaded file if metadata insertion fails.
        if uploaded:
            try:
                client.storage.from_(
                    get_storage_bucket_name()
                ).remove([storage_path])
            except Exception:
                pass

        raise


def find_document_by_storage_path(storage_path):
    """
    Find an existing production document
    using its unique Storage path.
    """

    response = (
        get_supabase_client()
        .table(DOCUMENT_TABLE)
        .select("*")
        .eq("storage_path", storage_path)
        .limit(1)
        .execute()
    )

    return response.data[0] if response.data else None


def update_document_status(
    document_id,
    status,
    chunk_count=0,
    error_message=None,
):
    """Update document processing status in Supabase."""

    allowed_statuses = {
        "uploaded",
        "processing",
        "processed",
        "failed",
    }

    if status not in allowed_statuses:
        raise ValueError("Invalid document status.")

    response = (
        get_supabase_client()
        .table(DOCUMENT_TABLE)
        .update({
            "status": status,
            "chunk_count": chunk_count,
            "error_message": error_message,
            "updated_at": datetime.now(
                timezone.utc
            ).isoformat(),
        })
        .eq("id", int(document_id))
        .execute()
    )

    return response.data


def store_chunks(document_id, chunks, embeddings):
    """
    Store document chunks and Sarvam embeddings
    in Supabase PostgreSQL.
    """

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Chunks and embeddings must have equal lengths."
        )

    if not chunks:
        return 0

    rows = []

    for chunk, embedding in zip(chunks, embeddings):

        if not isinstance(chunk, dict):
            raise ValueError("Invalid chunk format.")

        text = chunk.get("text", "").strip()

        if not text:
            raise ValueError("Document chunk is empty.")

        if len(embedding) != VECTOR_DIMENSION:
            raise ValueError(
                "Expected a 768-dimensional embedding."
            )

        vector = [
            float(value) for value in embedding
        ]

        if not all(
            math.isfinite(value) for value in vector
        ):
            raise ValueError(
                "Embedding contains invalid values."
            )

        rows.append({
            "document_id": int(document_id),
            "chunk_index": int(chunk["chunk_index"]),
            "page_number": int(chunk["page_number"]),
            "content": text,
            "embedding": vector,
        })

    client = get_supabase_client()

    # Delete old chunks before re-indexing this document.
    client.table(CHUNK_TABLE).delete().eq(
        "document_id",
        int(document_id),
    ).execute()

    stored = 0

    try:
        # Insert records in manageable batches.
        for start in range(0, len(rows), UPLOAD_BATCH_SIZE):

            batch = rows[
                start:start + UPLOAD_BATCH_SIZE
            ]

            client.table(CHUNK_TABLE).insert(
                batch
            ).execute()

            stored += len(batch)

    except Exception:
        # Clean up incomplete indexing.
        try:
            client.table(CHUNK_TABLE).delete().eq(
                "document_id",
                int(document_id),
            ).execute()
        except Exception:
            pass

        raise

    return stored


def search_chunks(query_embedding, match_count=5):
    """
    Search Supabase pgvector using Sarvam query embeddings.
    """

    if len(query_embedding) != VECTOR_DIMENSION:
        raise ValueError(
            "Expected a 768-dimensional query vector."
        )

    vector = [
        float(value) for value in query_embedding
    ]

    if not all(
        math.isfinite(value) for value in vector
    ):
        raise ValueError(
            "Query embedding contains invalid values."
        )

    if not 1 <= match_count <= 10:
        raise ValueError(
            "match_count must be between 1 and 10."
        )

    response = get_supabase_client().rpc(
        "match_campusdocs_chunks",
        {
            "query_embedding_json": vector,
            "match_count": match_count,
        },
    ).execute()

    return response.data or []


def list_documents():
    """Return the latest documents from Supabase."""

    response = (
        get_supabase_client()
        .table(DOCUMENT_TABLE)
        .select(
            "id,title,mime_type,file_size,status,"
            "chunk_count,created_at,storage_path"
        )
        .order("created_at", desc=True)
        .execute()
    )

    return response.data or []
