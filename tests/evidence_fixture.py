"""Synthetic review inputs so the tests run without the private catalogue."""
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import corroborated_editions as corroborated
import validate_rights as rights


REVIEW_VERSION = "synthetic-review"


def review_index():
    """Replace only the private review index; every other file is read normally."""
    index = rights.ROOT / "review/index.json"
    load = rights.load
    return patch.object(rights, "load", side_effect=lambda path: (
        {"catalog_version": REVIEW_VERSION} if Path(path) == index else load(path)))


@contextmanager
def empty_corroborated_selection():
    """Activate the corroborated providers without any private record."""
    evidence = {"review_version": REVIEW_VERSION, "checked_on": "2026-12-21", "snapshots": [], "records": []}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "selection.json"
        path.write_text(json.dumps(evidence), encoding="utf8")
        with patch.object(corroborated, "checked_file", return_value=path):
            yield
