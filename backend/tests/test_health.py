"""Test T0.2: health endpoint & konfigurasi.

AC T0.2: GET /api/v1/health -> 200 {"status":"ok", ...}; app membaca DATABASE_URL.

Test ini hermetik: tidak bergantung pada file .env nyata. Setiap test menyuntik
env lewat monkeypatch dan meng-override dependency get_settings, sehingga hasil
tidak berubah walau developer punya .env dengan LLM_PROVIDER/DATABASE_URL lain.
"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app

client = TestClient(app)


@pytest.fixture
def override_settings(monkeypatch):
    """Kembalikan fungsi untuk set env & override get_settings; bersihkan setelahnya."""

    def _apply(**env: str) -> None:
        for key in ("LLM_PROVIDER", "DATABASE_URL", "CORS_ORIGINS", "LOG_LEVEL"):
            monkeypatch.delenv(key, raising=False)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        settings = Settings(_env_file=None)  # abaikan file .env, pakai env OS
        app.dependency_overrides[get_settings] = lambda: settings

    yield _apply
    app.dependency_overrides.clear()


def test_health_returns_ok(override_settings) -> None:
    override_settings(LLM_PROVIDER="none")
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert set(body["components"]) == {"db", "ml", "llm", "blocklist"}


def test_health_llm_disabled_when_provider_none(override_settings) -> None:
    override_settings(LLM_PROVIDER="none")
    resp = client.get("/api/v1/health")
    assert resp.json()["components"]["llm"] == "disabled"


def test_health_llm_reports_provider_when_enabled(override_settings) -> None:
    override_settings(LLM_PROVIDER="gemini")
    resp = client.get("/api/v1/health")
    assert resp.json()["components"]["llm"] == "gemini"


def test_settings_reads_database_url() -> None:
    settings = Settings(_env_file=None)
    assert settings.database_url.startswith("postgresql")


def test_settings_parses_cors_origins_list(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000, http://example.test")
    settings = Settings(_env_file=None)
    assert settings.cors_origins_list == ["http://localhost:3000", "http://example.test"]
