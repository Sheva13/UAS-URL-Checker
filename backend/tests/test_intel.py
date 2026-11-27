"""Test T2.4: intel (WHOIS umur domain, TLS, blocklist) dengan mock jaringan.

Cache DB tidak dipakai di sini (db=None) — integrasi cache diuji terpisah
dengan PostgreSQL nyata (test_db_integration.py). Fokus: ketahanan input aneh.
"""

from datetime import UTC, datetime, timedelta

from app.analyzers.blocklist import blocklist_stats
from app.analyzers.intel import analyze_intel


def _codes(result):
    return {i.code for i in result.indicators}


def test_domain_baru():
    created = datetime.now(UTC) - timedelta(days=5)
    res = analyze_intel(
        "http://newdomain.example/",
        db=None,
        whois_fn=lambda d: created,
        tls_fn=lambda u: {"valid": True},
    )
    assert "URL_DOMAIN_AGE_NEW" in _codes(res)


def test_domain_muda():
    created = datetime.now(UTC) - timedelta(days=90)
    res = analyze_intel(
        "http://young.example/",
        db=None,
        whois_fn=lambda d: created,
        tls_fn=lambda u: {"valid": True},
    )
    assert "URL_DOMAIN_AGE_YOUNG" in _codes(res)


def test_domain_lama_tidak_ada_indikator_umur():
    created = datetime.now(UTC) - timedelta(days=2000)
    res = analyze_intel(
        "http://old.example/", db=None, whois_fn=lambda d: created, tls_fn=lambda u: {"valid": True}
    )
    assert "URL_DOMAIN_AGE_NEW" not in _codes(res)
    assert "URL_DOMAIN_AGE_YOUNG" not in _codes(res)


def test_whois_naive_datetime_tidak_crash():
    naive = datetime.now() - timedelta(days=10)  # tanpa tz
    res = analyze_intel(
        "http://naive.example/", db=None, whois_fn=lambda d: naive, tls_fn=lambda u: {"valid": True}
    )
    assert "URL_DOMAIN_AGE_NEW" in _codes(res)


def test_whois_list_dipakai_elemen_pertama():
    naive = datetime.now() - timedelta(days=3)
    res = analyze_intel(
        "http://list.example/",
        db=None,
        whois_fn=lambda d: [naive],
        tls_fn=lambda u: {"valid": True},
    )
    assert "URL_DOMAIN_AGE_NEW" in _codes(res)


def test_whois_none_atau_error_tidak_crash():
    def boom(d):
        raise RuntimeError("whois library error")

    res = analyze_intel("http://x.example/", db=None, whois_fn=boom, tls_fn=lambda u: None)
    # tidak ada indikator umur, tapi tidak raise
    assert "URL_DOMAIN_AGE_NEW" not in _codes(res)


def test_tls_invalid_indikator():
    res = analyze_intel(
        "http://badtls.example/",
        db=None,
        whois_fn=lambda d: None,
        tls_fn=lambda u: {"valid": False, "error": "cert expired"},
    )
    assert "URL_TLS_INVALID" in _codes(res)


def test_tls_valid_tidak_ada_indikator():
    res = analyze_intel(
        "http://oktls.example/", db=None, whois_fn=lambda d: None, tls_fn=lambda u: {"valid": True}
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
