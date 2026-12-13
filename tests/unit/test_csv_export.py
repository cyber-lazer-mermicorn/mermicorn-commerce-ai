"""CSV export must distinguish absent records from failed reads."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))


def test_missing_schema_is_not_empty(tmp_path):
    from commerce_ai.export import ExportService

    path = tmp_path / "test.db"
    with pytest.raises(sqlite3.OperationalError):
        ExportService(str(path)).export_csv("owner", "coins")


def test_unsupported_collection_does_not_create_db(tmp_path):
    from commerce_ai.export import ExportService

    path = tmp_path / "unused.db"
    with pytest.raises(ValueError):
        ExportService(str(path)).export_csv("owner", "users")
    assert not path.exists()
