
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from documents.models import Document

from rag.services import (
    extract_document_pages,
    build_document_chunks,
)

from rag.embeddings import embed_documents

from rag.vector_store import (
    store_document_chunks,
    delete_document_chunks,
    get_stored_chunk_count,
)


class Command(BaseCommand):
    help = "Re-index processed documents using Sarvam embeddings."

    def handle(self, *args, **options):

        documents = Document.objects.filter(
            status="processed"
        ).exclude(file="").order_by("id")

        if not documents.exists():
            raise CommandError(
                "No processed documents are available."
            )

        successful = 0
        failed = 0

        self.stdout.write(
            self.style.WARNING(
                "Starting Sarvam document re-indexing..."
            )
        )

        for document in documents:

            self.stdout.write(
                f"\nProcessing: {document.title} "
                f"(ID: {document.id})"
            )

            try:
                if not Path(document.file.path).is_file():
                    raise FileNotFoundError(
                        "Uploaded document file is missing."
                    )

                # 1. Extract original document text.
                pages = extract_document_pages(
                    document.file.path
                )

                # 2. Create overlapping chunks.
                chunks = build_document_chunks(pages)

                if not chunks:
                    raise ValueError(
                        "No readable text chunks found."
                    )

                # 3. Generate genuine Sarvam embeddings.
                embeddings = embed_documents(
                    chunks,
                    document_title=document.title,
                )

                # 4. Replace existing Sarvam vectors for this document.
                delete_document_chunks(
                    document.id,
                    mode="sarvam",
                )

                # 5. Store the new vectors and source metadata.
                count = store_document_chunks(
                    document_id=document.id,
                    document_title=document.title,
                    chunks=chunks,
                    embeddings=embeddings,
                    mode="sarvam",
                )

                if count != len(chunks):
                    raise RuntimeError(
                        "Stored chunk count does not match."
                    )

                successful += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Successfully indexed {count} chunks."
                    )
                )

            except Exception as error:

                failed += 1

                # Remove partial records if indexing failed.
                try:
                    delete_document_chunks(
                        document.id,
                        mode="sarvam",
                    )
                except Exception:
                    self.stderr.write(
                        "Warning: vector cleanup failed."
                    )

                self.stderr.write(
                    self.style.ERROR(
                        f"Failed: {document.title}: {error}"
                    )
                )

        total = get_stored_chunk_count(mode="sarvam")

        self.stdout.write("\n--- Re-indexing summary ---")
        self.stdout.write(f"Successful documents: {successful}")
        self.stdout.write(f"Failed documents: {failed}")
        self.stdout.write(f"Total Sarvam chunks: {total}")

        if failed:
            raise CommandError(
                "Some documents could not be indexed. "
                "Resolve the errors before activating Sarvam mode."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Sarvam document indexing completed successfully."
            )
        )
