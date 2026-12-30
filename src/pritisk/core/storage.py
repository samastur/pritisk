"""How production names static files."""

from __future__ import annotations

from whitenoise.storage import CompressedManifestStaticFilesStorage


class StaticStorage(CompressedManifestStaticFilesStorage):
    """Hashed file names, inside JavaScript modules too.

    Without this, only the module a page names gets a hashed address and
    the ones it imports do not. After a release a browser could then run
    a new module against an old, cached one.
    """

    support_js_module_import_aggregation = True
