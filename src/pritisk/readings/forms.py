from __future__ import annotations

from typing import Any

from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import gettext_lazy as _

from pritisk.readings.transfer import parse_file

# Two readings a day for some twenty years. It has to stay below Django's
# DATA_UPLOAD_MAX_MEMORY_SIZE, because the preview sends the entries back.
MAX_FILE_SIZE = 2 * 1024 * 1024


class ImportForm(forms.Form):
    """Asks for a file. Cleaning it returns the entries inside."""

    file = forms.FileField(
        label=_("File"),
        widget=forms.FileInput(attrs={"accept": ".json,.js"}),
    )

    def clean_file(self) -> list[Any]:
        """Read the file, if it is one of ours and not huge."""
        file: UploadedFile = self.cleaned_data["file"]
        if file.size is None or file.size > MAX_FILE_SIZE:
            raise forms.ValidationError(_("The file is larger than 2 MB."))
        try:
            text = file.read().decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise forms.ValidationError(_("This is not a JSON file.")) from exc
        return parse_file(text)


class ConfirmImportForm(forms.Form):
    """Carries the entries from the preview back to the server.

    Nothing is kept on the server in between, so a preview that is never
    confirmed leaves nothing behind.
    """

    entries = forms.CharField(widget=forms.HiddenInput)
    keep_clashes = forms.BooleanField(
        label=_("Import the clashing entries too, as separate readings"),
        required=False,
    )

    def clean_entries(self) -> list[Any]:
        """Read the entries again; they have been in the user's hands."""
        return parse_file(self.cleaned_data["entries"])
