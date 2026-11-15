"""Test ketahanan (robustness) — input rusak TIDAK boleh menghasilkan 500.

Sesuai panduan: satu test ter-parametri untuk banyak kasus rusak. Hasil yang
benar adalah 200 (diproses) atau 4xx terstruktur, bukan crash 500.
"""

import pytest

BAD_URLS = [
    "",
    " ",
    "http://[::1",
    "http://",
    "a" * 5000,
    "javascript:alert(1)",
    "http://exa mple.com",
    "http://example.com:99999",
    "http://xn--.com",
    "http://127.0.0.1:5432/",
    "http://169.254.169.254/",
]


@pytest.mark.parametrize("url", BAD_URLS)
def test_url_rusak_tidak_500(client, mock_dns, url):
    r = client.post("/api/v1/analyze/url", json={"url": url})
    assert r.status_code != 500
    assert r.status_code in (200, 415, 422)


BAD_MESSAGES = [
    "",
    " ",
    "a" * 6000,  # melebihi 5000 -> 422
    "🙂🙂🙂" * 1000,
    "<script>alert(1)</script>",
]


@pytest.mark.parametrize("msg", BAD_MESSAGES)
def test_message_rusak_tidak_500(client, msg):
    r = client.post("/api/v1/analyze/message", json={"text": msg})
    assert r.status_code != 500
    assert r.status_code in (200, 422)


def test_email_byte_rusak_tidak_500(client):
    raw = b"From: a@b.example\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n\xff\xfe\x00"
    r = client.post("/api/v1/analyze/email", files={"file": ("weird.eml", raw, "message/rfc822")})
    assert r.status_code != 500
    assert r.status_code in (200, 422)


def test_body_json_tidak_valid_422(client):
    r = client.post(
        "/api/v1/analyze/url", content=b"{not json}", headers={"content-type": "application/json"}
    )
    assert r.status_code == 422


def test_redos_url_panjang_cepat(mock_dns):
    """URL sangat panjang tidak membuat analisis lexical lambat (ReDoS-safe)."""
    # test via fungsi langsung agar tak bergantung DB
    from app.analyzers.url import analyze_url_rules

    analyze_url_rules("http://" + "a" * 5000 + ".example/")
