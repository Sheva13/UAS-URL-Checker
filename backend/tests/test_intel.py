"""Test T2.4: intel (RDAP umur domain, TLS, blocklist) dengan mock jaringan.

Cache DB tidak dipakai di sini (db=None) — integrasi cache diuji terpisah
dengan PostgreSQL nyata (test_db_integration.py). Fokus: ketahanan input aneh.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.analyzers.blocklist import blocklist_stats
from app.analyzers.intel import (
    RDAP_BOOTSTRAP_URL,
    _default_rdap,
    _rdap_base_urls,
    _rdap_creation_date,
    _reset_rdap_bootstrap_cache,
    analyze_intel,
)


@pytest.fixture(autouse=True)
def _clear_rdap_cache():
    _reset_rdap_bootstrap_cache()
    yield
    _reset_rdap_bootstrap_cache()


def _codes(result):
    return {i.code for i in result.indicators}


def test_domain_baru():
    created = datetime.now(UTC) - timedelta(days=5)
    res = analyze_intel(
        "http://newdomain.example/",
        db=None,
        rdap_fn=lambda d: created,
        tls_fn=lambda u: {"valid": True},
    )
    assert "URL_DOMAIN_AGE_NEW" in _codes(res)


def test_domain_muda():
    created = datetime.now(UTC) - timedelta(days=90)
    res = analyze_intel(
        "http://young.example/",
        db=None,
        rdap_fn=lambda d: created,
        tls_fn=lambda u: {"valid": True},
    )
    assert "URL_DOMAIN_AGE_YOUNG" in _codes(res)


def test_domain_lama_tidak_ada_indikator_umur():
    created = datetime.now(UTC) - timedelta(days=2000)
    res = analyze_intel(
        "http://old.example/", db=None, rdap_fn=lambda d: created, tls_fn=lambda u: {"valid": True}
    )
    assert "URL_DOMAIN_AGE_NEW" not in _codes(res)
    assert "URL_DOMAIN_AGE_YOUNG" not in _codes(res)


def test_rdap_naive_datetime_tidak_crash():
    naive = datetime.now() - timedelta(days=10)  # tanpa tz
    res = analyze_intel(
        "http://naive.example/", db=None, rdap_fn=lambda d: naive, tls_fn=lambda u: {"valid": True}
    )
    assert "URL_DOMAIN_AGE_NEW" in _codes(res)


def test_rdap_list_dipakai_elemen_pertama():
    naive = datetime.now() - timedelta(days=3)
    res = analyze_intel(
        "http://list.example/",
        db=None,
        rdap_fn=lambda d: [naive],
        tls_fn=lambda u: {"valid": True},
    )
    assert "URL_DOMAIN_AGE_NEW" in _codes(res)


def test_rdap_none_atau_error_tidak_crash():
    def boom(d):
        raise RuntimeError("rdap client error")

    res = analyze_intel("http://x.example/", db=None, rdap_fn=boom, tls_fn=lambda u: None)
    # tidak ada indikator umur, tapi tidak raise
    assert "URL_DOMAIN_AGE_NEW" not in _codes(res)


def test_tls_invalid_indikator():
    res = analyze_intel(
        "http://badtls.example/",
        db=None,
        rdap_fn=lambda d: None,
        tls_fn=lambda u: {"valid": False, "error": "cert expired"},
    )
    assert "URL_TLS_INVALID" in _codes(res)


def test_tls_valid_tidak_ada_indikator():
    res = analyze_intel(
        "http://oktls.example/", db=None, rdap_fn=lambda d: None, tls_fn=lambda u: {"valid": True}
    )
    assert "URL_TLS_INVALID" not in _codes(res)


def test_blocklist_hit_selalu_aktif():
    res = analyze_intel("http://contoh-phishing.example/", db=None, enable_active_checks=False)
    assert "URL_BLOCKLIST_HIT" in _codes(res)


def test_active_checks_off_hanya_blocklist():
    res = analyze_intel("http://random.example/", db=None, enable_active_checks=False)
    assert all(i.category == "intel" for i in res.indicators)
    # tanpa blocklist -> kosong
    assert _codes(res) == set()


def test_blocklist_stats_file(tmp_path):
    path = tmp_path / "blocklist.txt"
    path.write_text("# komentar\ncontoh-phishing.example\nbad.example\n", encoding="utf-8")

    entries, updated_at = blocklist_stats(path)

    assert entries == 2
    assert updated_at is not None


def test_blocklist_stats_file_tidak_ada(tmp_path):
    entries, updated_at = blocklist_stats(tmp_path / "tidak-ada.txt")

    assert entries == 0
    assert updated_at is None


def test_rdap_creation_date_dari_event_registration():
    payload = {
        "events": [
            {"eventAction": "last changed", "eventDate": "2025-01-01T00:00:00Z"},
            {"eventAction": "registration", "eventDate": "2020-01-02T03:04:05Z"},
        ]
    }
    assert _rdap_creation_date(payload) == datetime(2020, 1, 2, 3, 4, 5, tzinfo=UTC)


def test_rdap_creation_date_dari_entity_registrant():
    payload = {
        "entities": [
            {"roles": ["registrar"]},
            {
                "roles": ["registrant"],
                "events": [{"eventAction": "registered", "eventDate": "2019-05-06T00:00:00+00:00"}],
            },
        ]
    }
    assert _rdap_creation_date(payload) == datetime(2019, 5, 6, tzinfo=UTC)


def test_rdap_creation_date_input_aneh_tidak_crash():
    assert _rdap_creation_date(None) is None
    assert _rdap_creation_date([]) is None
    assert _rdap_creation_date({"events": "bukan list"}) is None
    assert (
        _rdap_creation_date(
            {"events": [{"eventAction": "registration", "eventDate": "bukan tanggal"}]}
        )
        is None
    )


def test_rdap_base_urls_pilih_suffix_terpanjang_dan_https():
    bootstrap = {
        "services": [
            [["com", "net"], ["https://rdap.verisign.com/com/v1/"]],
            [["uk"], ["http://rdap.nic.uk/"]],
            [["co.uk"], ["https://rdap.nominet.uk/co.uk/"]],
        ]
    }
    assert _rdap_base_urls("example.co.uk", bootstrap) == ["https://rdap.nominet.uk/co.uk/"]
    assert _rdap_base_urls("example.com", bootstrap) == ["https://rdap.verisign.com/com/v1/"]
    assert _rdap_base_urls("example.uk", bootstrap) == []
    assert _rdap_base_urls("example.com", None) == []


def test_default_rdap_memakai_bootstrap_lalu_registry():
    calls = []

    def fake_fetch(url, *, timeout):
        calls.append(url)
        if url == RDAP_BOOTSTRAP_URL:
            return {"services": [[["com"], ["https://rdap.example/"]]]}
        return {"events": [{"eventAction": "registration", "eventDate": "2020-01-02T00:00:00Z"}]}

    created = _default_rdap("example.com", json_fetch=fake_fetch)

    assert created == datetime(2020, 1, 2, tzinfo=UTC)
    assert calls == [RDAP_BOOTSTRAP_URL, "https://rdap.example/domain/example.com"]


def test_default_rdap_fallback_rdap_org_bila_bootstrap_gagal():
    calls = []

    def fake_fetch(url, *, timeout):
        calls.append(url)
        if url == RDAP_BOOTSTRAP_URL:
            return None
        return {"events": [{"eventAction": "registration", "eventDate": "2021-02-03T00:00:00Z"}]}

    created = _default_rdap("example.id", json_fetch=fake_fetch)

    assert created == datetime(2021, 2, 3, tzinfo=UTC)
    assert calls[-1] == "https://rdap.org/domain/example.id"


def test_default_rdap_lanjut_fallback_bila_registry_tanpa_tanggal():
    calls = []

    def fake_fetch(url, *, timeout):
        calls.append(url)
        if url == RDAP_BOOTSTRAP_URL:
            return {"services": [[["com"], ["https://rdap.example/"]]]}
        if "rdap.example" in url:
            return {"events": []}
        return {"events": [{"eventAction": "registration", "eventDate": "2022-03-04T00:00:00Z"}]}

    created = _default_rdap("example.com", json_fetch=fake_fetch)

    assert created == datetime(2022, 3, 4, tzinfo=UTC)
    assert calls[-1] == "https://rdap.org/domain/example.com"
