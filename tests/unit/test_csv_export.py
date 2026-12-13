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


def test_csv_route_and_validator_follow_one_registry(tmp_path, monkeypatch):
    from types import MappingProxyType, SimpleNamespace

    from commerce_ai import export

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    import api

    registry = dict(getattr(export, "EXPORT_SERVICES", {}))
    registry["synthetic_extra"] = "extra"
    monkeypatch.setattr(export, "EXPORT_SERVICES", MappingProxyType(registry), raising=False)
    path = tmp_path / "extra.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE synthetic_extra (name TEXT, owner_id TEXT)")
        conn.executemany(
            "INSERT INTO synthetic_extra VALUES (?, ?)",
            [("mine", "owner"), ("other", "foreign")],
        )

    def get_stack(service):
        assert service == "extra"
        return SimpleNamespace(db=SimpleNamespace(db_path=path))

    monkeypatch.setattr(api, "get_stack", get_stack)
    response = api.export_csv("synthetic_extra", {"id": "owner"})
    assert response.status_code == 200
    assert b"mine" in response.body
    assert b"other" not in response.body
