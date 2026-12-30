from __future__ import annotations

import json
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from pritisk.api import api

SCHEMA_PATH = Path(settings.BASE_DIR) / "docs" / "openapi.json"


def render_schema() -> str:
    """Return the API's description, byte for byte the same every time."""
    return json.dumps(api.get_openapi_schema(), indent=2, sort_keys=True) + "\n"


class Command(BaseCommand):
    help = "Write docs/openapi.json, from which API clients can be generated."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--check",
            action="store_true",
            help="Fail if the file is out of date instead of writing it.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        current = SCHEMA_PATH.read_text("utf-8") if SCHEMA_PATH.is_file() else ""
        if current == render_schema():
            self.stdout.write("docs/openapi.json is up to date.")
        elif options["check"]:
            raise CommandError(
                "docs/openapi.json is out of date. Run: "
                "uv run python manage.py export_openapi"
            )
        else:
            SCHEMA_PATH.write_text(render_schema(), "utf-8")
            self.stdout.write("Wrote docs/openapi.json.")
