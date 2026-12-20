
from pathlib import Path

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from documents.models import Document

from rag.services import (
    extract_document_pages,
    build_document_chunks,
)

from rag.embeddings import embed_documents

from rag.supabase_store import (
    upload_document,
    update_document_status,
    store_chunks,
    find_document_by_storage_path,
)


class Command(BaseCommand):
    help = "Migrate local processed documents to Supabase."

    def handle(self, *args, **options):

        documents = (
            Document.objects
            .filter(status="processed")
            .exclude(file="")
            .order_by("id")
        )

        if not documents.exists():
            raise CommandError(
                "No processed local documents found."
            )

        successful = 0
        failed = 0
        total_chunks = 0

        self.stdout.write(
            self.style.WARNING(
                "Starting local-to-Supabase migration..."
            )
        )

        for document in documents:

            storage_key = f"local-{document.id}"

            filename = Path(document.file.name).name

            storage_path = (
                f"documents/{storage_key}/{filename}"
            )

            remote_document = None

            self.stdout.write(
                f"\nProcessing: {document.title} "
                f"(Local ID: {document.id})"
            )

            try:
                local_path = Path(document.file.path)

                if not local_path.is_file():
                    raise FileNotFoundError(
                        "Local document file is missing."
                    )

                # 1. Check for an existing production record.
                remote_document = find_document_by_storage_path(
                    storage_path
                )

                # 2. Upload only if the production record is absent.
                if remote_document is None:

                    remote_document = upload_document(
                        local_path,
                        title=document.title,
                        storage_key=storage_key,
                    )

                remote_id = remote_document["id"]

                # 3. Mark document as processing.
                update_document_status(
                    remote_id,
                    "processing",
                )

                # 4. Extract document text.
                pages = extract_document_pages(
                    str(local_path)
                )

                # 5. Generate chunks.
                chunks = build_document_chunks(pages)

                if not chunks:
                    raise ValueError(
                        "No readable document chunks found."
                    )

                # 6. Generate real Sarvam embeddings.
                embeddings = embed_documents(
                    chunks,
                    document_title=document.title,
                )

                # 7. Store vectors in Supabase.
                stored = store_chunks(
                    remote_id,
                    chunks,
                    embeddings,
                )

                if stored != len(chunks):
                    raise RuntimeError(
                        "Stored chunk count does not match."
                    )

                # 8. Mark the production document as processed.
                update_document_status(
                    remote_id,
                    "processed",
                    chunk_count=stored,
                )

                successful += 1
                total_chunks += stored

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Successfully migrated: {document.title} "
                        f"| Production ID: {remote_id} "
                        f"| Chunks: {stored}"
                    )
                )

            except Exception as error:

                failed += 1

                if remote_document is not None:
                    try:
                        update_document_status(
                            remote_document["id"],
                            "failed",
                            error_message=str(error)[:1000],
                        )
                    except Exception:
                        self.stderr.write(
                            "Could not update production status."
                        )

                self.stderr.write(
                    self.style.ERROR(
                        f"Migration failed for {document.title}: {error}"
                    )
                )

        self.stdout.write("\n========== MIGRATION SUMMARY ==========")

        self.stdout.write(f"Successful documents: {successful}")
        self.stdout.write(f"Failed documents: {failed}")
        self.stdout.write(f"Total chunks stored: {total_chunks}")

        if failed:
            raise CommandError(
                "Some documents failed migration. "
                "Review the errors before continuing."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "All documents migrated to Supabase successfully!"
            )
        )
