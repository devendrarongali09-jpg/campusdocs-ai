
import logging
import tempfile

from pathlib import Path

from django.contrib import messages
from django.shortcuts import render, redirect

from .forms import DocumentUploadForm
from .models import Document

from rag.configuration import get_rag_mode
from rag.services import (
    extract_document_pages,
    build_document_chunks,
)


logger = logging.getLogger(__name__)


def log_exception_safely(message, exc):
    """
    Log exception types without exposing API credentials,
    authorization headers, or sensitive exception messages.
    """

    logger.error(
        "%s Exception type: %s",
        message,
        type(exc).__name__,
    )

    cause = exc.__cause__ or exc.__context__
    seen = set()

    while cause is not None and id(cause) not in seen:
        seen.add(id(cause))

        logger.error(
            "%s Underlying exception type: %s",
            message,
            type(cause).__name__,
        )

        cause = cause.__cause__ or cause.__context__


def process_supabase_upload(uploaded_file):
    """
    Temporarily save an uploaded file, copy it to private
    Supabase Storage, and index it using Sarvam embeddings.
    No permanent Render-local file is required.
    """

    from rag.embeddings import embed_documents

    from rag.supabase_store import (
        upload_document,
        update_document_status,
        store_chunks,
    )

    filename = Path(uploaded_file.name).name
    remote_document = None

    with tempfile.TemporaryDirectory(
        prefix="campusdocs_"
    ) as temporary_directory:

        local_path = Path(temporary_directory) / filename

        # Temporarily save the Django upload for extraction.
        with local_path.open("wb") as destination:
            for file_chunk in uploaded_file.chunks():
                destination.write(file_chunk)

        try:
            # 1. Upload original file to private Supabase Storage.
            remote_document = upload_document(
                local_path,
                title=filename,
            )

            document_id = remote_document["id"]

            # 2. Update processing status.
            update_document_status(
                document_id,
                "processing",
            )

            # 3. Extract text.
            pages = extract_document_pages(
                str(local_path)
            )

            # 4. Generate chunks.
            chunks = build_document_chunks(pages)

            if not chunks:
                raise ValueError(
                    "No readable document chunks were generated."
                )

            # 5. Generate genuine Sarvam embeddings.
            embeddings = embed_documents(
                chunks,
                document_title=filename,
            )

            # 6. Store text and vectors in Supabase pgvector.
            stored_count = store_chunks(
                document_id,
                chunks,
                embeddings,
            )

            if stored_count != len(chunks):
                raise RuntimeError(
                    "Stored chunk count does not match."
                )

            # 7. Mark document as successfully processed.
            update_document_status(
                document_id,
                "processed",
                chunk_count=stored_count,
            )

            return stored_count

        except Exception as exc:

            log_exception_safely(
                "Supabase upload/processing failed.",
                exc,
            )

            # Mark the document as failed if it was already uploaded.
            if remote_document is not None:
                try:
                    update_document_status(
                        remote_document["id"],
                        "failed",
                        error_message=(
                            "Document processing failed. "
                            "Check server logs."
                        ),
                    )

                except Exception as status_exc:

                    log_exception_safely(
                        "Could not update document status.",
                        status_exc,
                    )

            raise


def process_offline_upload(uploaded_file):
    """Preserve the existing local SQLite and ChromaDB workflow."""

    from rag.offline_embeddings import embed_documents

    from rag.vector_store import store_document_chunks

    filename = Path(uploaded_file.name).name

    document = Document(
        title=filename[:255],
        status="processing",
    )

    document.file = uploaded_file
    document.save()

    try:
        pages = extract_document_pages(
            document.file.path
        )

        chunks = build_document_chunks(pages)

        if not chunks:
            raise ValueError(
                "No readable document chunks were generated."
            )

        embeddings = embed_documents(
            chunks,
            document_title=document.title,
        )

        stored_count = store_document_chunks(
            document_id=document.id,
            document_title=document.title,
            chunks=chunks,
            embeddings=embeddings,
            mode="offline",
        )

        document.status = "processed"
        document.chunk_count = stored_count
        document.error_message = ""
        document.save()

        return stored_count

    except Exception as exc:

        log_exception_safely(
            "Offline document processing failed.",
            exc,
        )

        document.status = "failed"
        document.chunk_count = 0
        document.error_message = (
            "Document processing failed. "
            "Check server logs."
        )
        document.save()

        raise


def document_list(request):
    """Display documents and handle uploads in the selected mode."""

    try:
        mode = get_rag_mode()

    except Exception as exc:

        log_exception_safely(
            "Unable to determine RAG mode.",
            exc,
        )

        messages.error(
            request,
            "Application configuration error.",
        )

        mode = "offline"

    if request.method == "POST":

        form = DocumentUploadForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():

            uploaded_file = form.cleaned_data["file"]

            try:
                if mode == "sarvam":

                    stored_count = process_supabase_upload(
                        uploaded_file
                    )

                else:

                    stored_count = process_offline_upload(
                        uploaded_file
                    )

                messages.success(
                    request,
                    f"{Path(uploaded_file.name).name} processed "
                    f"successfully. {stored_count} chunks indexed "
                    f"using {mode} mode.",
                )

            except Exception as exc:

                log_exception_safely(
                    "Document upload failed.",
                    exc,
                )

                messages.error(
                    request,
                    "Document processing failed. "
                    "Please check the server logs.",
                )

            return redirect("documents:list")

        messages.error(
            request,
            "Please correct the upload form errors.",
        )

    else:
        form = DocumentUploadForm()

    # Retrieve the appropriate document library.
    if mode == "sarvam":

        from rag.supabase_store import list_documents

        try:
            documents = list_documents()

        except Exception as exc:

            log_exception_safely(
                "Could not retrieve Supabase documents.",
                exc,
            )

            documents = []

            messages.error(
                request,
                "Unable to load the production document library.",
            )

    else:
        documents = Document.objects.all()

    return render(
        request,
        "documents/document_list.html",
        {
            "form": form,
            "documents": documents,
            "mode": mode,
        },
    )
