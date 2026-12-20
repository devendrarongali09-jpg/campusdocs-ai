
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase

from .services import (
    extract_document_pages,
    split_into_chunks,
    build_document_chunks,
)


class DocumentExtractionTests(SimpleTestCase):
    """Test document text extraction."""

    def test_extracts_txt_file(self):
        with TemporaryDirectory() as directory:
            file_path = Path(directory) / "sample.txt"
            file_path.write_text(
                "Campus library closes at 8 PM.",
                encoding="utf-8",
            )

            pages = extract_document_pages(file_path)

        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["page_number"], 1)
        self.assertIn("8 PM", pages[0]["text"])

    def test_rejects_empty_txt_file(self):
        with TemporaryDirectory() as directory:
            file_path = Path(directory) / "empty.txt"
            file_path.write_text("", encoding="utf-8")

            with self.assertRaises(ValueError):
                extract_document_pages(file_path)

    def test_rejects_unsupported_file_type(self):
        with TemporaryDirectory() as directory:
            file_path = Path(directory) / "sample.csv"
            file_path.write_text(
                "name,value",
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                extract_document_pages(file_path)


class TextChunkingTests(SimpleTestCase):
    """Test overlapping text chunk creation."""

    def test_splits_long_text_into_chunks(self):
        text = (
            "alpha beta gamma delta epsilon zeta eta theta "
            "iota kappa lambda mu nu xi omicron pi rho sigma tau"
        )

        chunks = split_into_chunks(
            text,
            chunk_size=25,
            overlap=5,
        )

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunks))

    def test_preserves_overlap_between_chunks(self):
        text = (
            "alpha beta gamma delta epsilon zeta eta theta "
            "iota kappa lambda mu nu xi omicron pi rho sigma tau"
        )

        chunks = split_into_chunks(
            text,
            chunk_size=25,
            overlap=5,
        )

        # The selected test text creates a shared boundary word.
        self.assertTrue(
            chunks[0].split()[-1] in chunks[1].split()
        )

    def test_normalizes_whitespace(self):
        text = "Campus   library\ncloses\tat 8 PM."

        chunks = split_into_chunks(text)

        self.assertEqual(
            chunks,
            ["Campus library closes at 8 PM."],
        )

    def test_returns_empty_list_for_empty_text(self):
        self.assertEqual(split_into_chunks("   "), [])

    def test_rejects_invalid_chunk_settings(self):
        with self.assertRaises(ValueError):
            split_into_chunks(
                "Sample text",
                chunk_size=100,
                overlap=100,
            )

        with self.assertRaises(ValueError):
            split_into_chunks(
                "Sample text",
                chunk_size=0,
                overlap=0,
            )


class DocumentChunkMetadataTests(SimpleTestCase):
    """Test chunk metadata and page-number preservation."""

    def test_preserves_page_numbers(self):
        pages = [
            {
                "page_number": 1,
                "text": "Library closes at 8 PM.",
            },
            {
                "page_number": 2,
                "text": "Help desk operates from 10 AM to 4 PM.",
            },
        ]

        chunks = build_document_chunks(pages)

        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["page_number"], 1)
        self.assertEqual(chunks[1]["page_number"], 2)

    def test_assigns_sequential_chunk_indexes(self):
        pages = [
            {
                "page_number": 1,
                "text": "First page content.",
            },
            {
                "page_number": 2,
                "text": "Second page content.",
            },
        ]

        chunks = build_document_chunks(pages)

        indexes = [
            chunk["chunk_index"]
            for chunk in chunks
        ]

        self.assertEqual(indexes, [0, 1])

    def test_preserves_chunk_text(self):
        pages = [
            {
                "page_number": 1,
                "text": "Campus library closes at 8 PM.",
            }
        ]

        chunks = build_document_chunks(pages)

        self.assertIn(
            "Campus library closes at 8 PM.",
            chunks[0]["text"],
        )
