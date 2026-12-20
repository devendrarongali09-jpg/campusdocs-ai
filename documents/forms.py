
from pathlib import Path

from django import forms
from .models import Document


class DocumentUploadForm(forms.ModelForm):
    """Validate uploaded PDF and TXT documents."""

    class Meta:
        model = Document
        fields = ["file"]

    def clean_file(self):
        uploaded_file = self.cleaned_data.get("file")

        if not uploaded_file:
            raise forms.ValidationError(
                "Please select a document."
            )

        extension = Path(uploaded_file.name).suffix.lower()

        if extension not in [".pdf", ".txt"]:
            raise forms.ValidationError(
                "Only PDF and TXT files are supported."
            )

        max_size = 10 * 1024 * 1024

        if uploaded_file.size > max_size:
            raise forms.ValidationError(
                "File size must not exceed 10 MB."
            )

        if uploaded_file.size == 0:
            raise forms.ValidationError(
                "The uploaded file is empty."
            )

        return uploaded_file
