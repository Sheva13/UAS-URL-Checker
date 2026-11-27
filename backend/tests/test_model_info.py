"""Test T3.7: endpoint ``GET /model/info``.

Runtime ML dan blocklist di-mock agar test tidak bergantung pada artefak model
atau isi blocklist nyata.
"""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.api import routes_model
from app.core.config import Settings, get_settings
from app.main import app

client = TestClient(app)


@pytest.fixture
def override_settings():
    """Override dependency settings agar hasil tidak bergantung .env developer."""

    def _apply(**values) -> None:
        settings = Settings(_env_file=None, **values)
        app.dependency_overrides[get_settings] = lambda: settings

    yield _apply
    app.dependency_overrides.clear()


def _full_model_info() -> dict:
    return {
        "url_model": {
            "version": "url-test",
            "trained_on": "2026-11-27",
            "dataset": {"source": "test", "n_train": 10, "n_test": 2},
            "metrics": {"precision": 0.9, "recall": 0.8, "f1": 0.85, "roc_auc": 0.95},
        },
        "text_model": None,
    }


def test_model_info_200_dengan_model_dan_blocklist(override_settings, monkeypatch):
    class _FakeRuntime:
        def model_info(self):
            return _full_model_info()

    monkeypatch.setattr(routes_model, "get_ml_runtime", lambda: _FakeRuntime())
    monkeypatch.setattr(
        routes_model,
        "blocklist_stats",
        lambda: (3, datetime(2026, 11, 15, tzinfo=UTC)),
    )
    override_settings(llm_provider="none", llm_model="")

    resp = client.get("/api/v1/model/info")

    assert resp.status_code == 200
    body = resp.json()
    assert body["url_model"]["version"] == "url-test"
    assert body["url_model"]["metrics"]["f1"] == 0.85
    assert body["text_model"] is None
    assert body["llm"] == {"provider": "none", "model": "", "enabled": False}
    assert body["blocklist"]["entries"] == 3
    assert body["blocklist"]["updated_at"].startswith("2026-11-15")


def test_model_info_200_saat_model_belum_tersedia(override_settings, monkeypatch):
    class _EmptyRuntime:
        def model_info(self):
            return {"url_model": None, "text_model": None}

    monkeypatch.setattr(routes_model, "get_ml_runtime", lambda: _EmptyRuntime())
    monkeypatch.setattr(routes_model, "blocklist_stats", lambda: (0, None))
    override_settings(llm_provider="none", llm_model="")

    resp = client.get("/api/v1/model/info")

    assert resp.status_code == 200
    body = resp.json()
    assert body["url_model"] is None
    assert body["text_model"] is None
    assert body["blocklist"] == {"entries": 0, "updated_at": None}


def test_model_info_llm_enabled(override_settings, monkeypatch):
    class _EmptyRuntime:
        def model_info(self):
            return {"url_model": None, "text_model": None}

    monkeypatch.setattr(routes_model, "get_ml_runtime", lambda: _EmptyRuntime())
    monkeypatch.setattr(routes_model, "blocklist_stats", lambda: (0, None))
    override_settings(llm_provider="gemini", llm_model="gemini-1.5")

    body = client.get("/api/v1/model/info").json()

    assert body["llm"] == {"provider": "gemini", "model": "gemini-1.5", "enabled": True}
