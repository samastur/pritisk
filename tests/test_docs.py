from pathlib import Path

from django.conf import settings

from pritisk.core import errors

DOCS = Path(settings.BASE_DIR) / "docs"


def test_every_api_error_is_documented() -> None:
    """Clients can look up each code and its status."""
    page = (DOCS / "api.md").read_text("utf-8")
    missing = [
        code
        for code, entry in errors.registry().items()
        # OPS codes are for whoever runs the server; TEST ones are made up.
        if not code.startswith(("PRT-OPS", "PRT-TEST"))
        and f"| `{code}` | {entry.http_status} |" not in page
    ]
    assert missing == []
