"""A healthy build must not disguise a missing store or a missing Python runtime."""
import importlib
import json
import re
import sqlite3
import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


def test_schema_routing_and_runtime_dependencies():
    routes = json.loads((ROOT / "vercel.json").read_text())["routes"]
    for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        assert next(r["dest"] for r in routes if re.fullmatch(r["src"], path)) == "api.py"
    runtime = (ROOT / "requirements.txt").read_text().split("# Dev/Test", 1)[0]
    requirements = {s.strip() for s in runtime.splitlines() if s.strip() and not s.startswith("#")}
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert requirements == set(project["dependencies"])


def test_read_only_host_serves_docs_not_false_readiness(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT))
    api = importlib.import_module("api")
    monkeypatch.setenv("VERCEL", "1")

    def inaccessible_store():
        # Actual SQLITE_CANTOPEN, without touching a live customer store.
        sqlite3.connect(str(tmp_path / "missing" / "data.db"))

    monkeypatch.setattr(api, "initialize_service_tables", inaccessible_store)
    monkeypatch.setattr(api.app.state, "storage_unavailable", False, raising=False)
    with TestClient(api.app) as client:
        assert client.get("/docs").status_code == 200
        assert "openapi" in client.get("/openapi.json").json()
        for response in (client.get("/health"), client.get("/api/coins"),
                         client.post("/auth/register", json={})):
            assert response.status_code == 503
            assert response.json()["detail"] == "Durable storage unavailable"
    monkeypatch.delenv("VERCEL")
    with pytest.raises(sqlite3.OperationalError):
        api.startup()
