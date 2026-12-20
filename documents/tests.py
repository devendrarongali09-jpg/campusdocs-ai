
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from .forms import DocumentUploadForm


class DocumentUploadFormTests(SimpleTestCase):
    """Test validation of uploaded PDF and TXT files."""

    def make_file(self, name, content=b"Sample document content"):
        return SimpleUploadedFile(
            name=name,
            content=content,
            content_type="application/octet-stream",
        )

    def test_accepts_valid_txt_file(self):
        uploaded_file = self.make_file("guide.txt")

        form = DocumentUploadForm(
            data={},
            files={"file": uploaded_file},
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_accepts_valid_pdf_file(self):
        uploaded_file = self.make_file(
            "handbook.pdf",
            content=b"PDF test content",
        )

        form = DocumentUploadForm(
            data={},
            files={"file": uploaded_file},
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_rejects_unsupported_file_extension(self):
        uploaded_file = self.make_file(
            "data.csv",
            content=b"name,value",
        )

        form = DocumentUploadForm(
            data={},
            files={"file": uploaded_file},
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            "Only PDF and TXT files are supported.",
            form.errors["file"],
        )

    def test_rejects_file_larger_than_10_mb(self):
        uploaded_file = self.make_file(
            "large.txt",
            content=b"x" * (10 * 1024 * 1024 + 1),
        )

        form = DocumentUploadForm(
            data={},
            files={"file": uploaded_file},
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            "File size must not exceed 10 MB.",
            form.errors["file"],
        )

    def test_rejects_empty_file(self):
        uploaded_file = self.make_file(
            "empty.txt",
            content=b"",
        )

        form = DocumentUploadForm(
            data={},
            files={"file": uploaded_file},
        )

        self.assertFalse(form.is_valid())

    def test_rejects_missing_file(self):
        form = DocumentUploadForm(
            data={},
            files={},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("file", form.errors)
