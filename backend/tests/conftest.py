"""Fixture bersama test backend — memakai **PostgreSQL** (bukan SQLite).

Alasan: perilaku produksi (UUID, JSONB, `gen_random_uuid()`, `ON CONFLICT`,
autoincrement BIGSERIAL) hanya benar-benar teruji di PostgreSQL. Sesuai
`09_TEST_PLAN.md §2`.

Isolasi: skema dibuat sekali per sesi; tiap test dibungkus transaksi yang
di-rollback (lewat `join_transaction_mode="create_savepoint"` sehingga
`session.commit()` di kode aplikasi hanya melepas SAVEPOINT, bukan commit final).

Butuh database test. Default:
    postgresql+psycopg://phishlens:change_me_local_only@127.0.0.1:5433/phishlens_test
Bisa dioverride lewat env TEST_DATABASE_URL (dipakai CI).
"""

import os
import socket

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import Settings, get_settings
from app.core.ratelimit import reset_rate_limit
from app.db.models import Base
from app.db.session import get_db
from app.main import app

DEFAULT_TEST_DB = (
    "postgresql+psycopg://phishlens:change_me_local_only@127.0.0.1:5433/phishlens_test"
)


def _test_db_url() -> str:
    return os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB)


@pytest.fixture(autouse=True)
def _clear_ratelimit():
    """Cegah penghitung rate-limit menumpuk antar test."""
    reset_rate_limit()
    yield
    reset_rate_limit()


@pytest.fixture(scope="session")
def pg_engine():
    """Engine PostgreSQL test; skema dibuat dari model (drop+create sekali)."""
    engine = create_engine(_test_db_url(), poolclass=NullPool)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db_session(pg_engine):
    """Sesi DB terisolasi: semua perubahan di-rollback di akhir test."""
    connection = pg_engine.connect()
    trans = connection.begin()
    Session = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
    session = Session()
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        connection.close()


@pytest.fixture
def client(db_session):
    """TestClient dengan get_db & get_settings uji (tanpa jaringan)."""

    def _get_db():
        yield db_session

    test_settings = Settings(
        _env_file=None,
        enable_active_checks=False,  # hindari WHOIS/TLS asli saat test
        rate_limit_per_minute=100000,
        llm_provider="none",
    )
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def mock_dns(monkeypatch):
    """Arahkan resolve DNS domain ke satu IP publik (tanpa jaringan nyata).

    Alamat IP literal (mis. 127.0.0.1 untuk koneksi PostgreSQL) tetap memakai
    resolver asli agar koneksi DB tidak terganggu.
    """
    import ipaddress

    orig = socket.getaddrinfo

    def fake_getaddrinfo(host, port, *args, **kwargs):
        try:
            ipaddress.ip_address(str(host))
        except ValueError:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]
        return orig(host, port, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
