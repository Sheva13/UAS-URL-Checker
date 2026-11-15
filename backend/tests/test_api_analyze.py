"""Test T2.6/T4.2/T4.5: endpoint analisis (butuh PostgreSQL via fixture)."""

from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def test_analyze_url_aman(client, mock_dns):
    r = client.post("/api/v1/analyze/url", json={"url": "https://www.google.com"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["type"] == "url"
    assert body["verdict"] in ("safe", "suspicious", "phishing")
    assert body["target_url"] == "https://www.google.com"
    assert "scores" in body and "indicators" in body


def test_analyze_url_ditolak_ssrf(client):
    r = client.post("/api/v1/analyze/url", json={"url": "http://127.0.0.1:5432/"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_analyze_url_metadata_ditolak(client):
    r = client.post("/api/v1/analyze/url", json={"url": "http://169.254.169.254/latest"})
    assert r.status_code == 422


def test_analyze_url_kosong_422(client):
    r = client.post("/api/v1/analyze/url", json={"url": ""})
    assert r.status_code == 422


def test_analyze_message_phishing(client):
    text = "Paket Anda tertahan. Bayar biaya Rp15.000 di http://bit.ly/abc123 sekarang"
    r = client.post("/api/v1/analyze/message", json={"text": text})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["type"] == "message"
    assert body["verdict"] in ("suspicious", "phishing")
    assert len(body["indicators"]) > 0
    assert body["extracted_urls"]


def test_analyze_message_normal(client):
    r = client.post("/api/v1/analyze/message", json={"text": "Besok ketemu jam 10 di kampus"})
    assert r.status_code == 200
    assert r.json()["verdict"] == "safe"


def test_analyze_email_phishing(client):
    data = (FIXTURES / "phish_spf_fail.eml").read_bytes()
    r = client.post("/api/v1/analyze/email", files={"file": ("phish.eml", data, "message/rfc822")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["type"] == "email"
    assert body["verdict"] in ("suspicious", "phishing")
    assert body["email"] is not None
    assert (
        body["email"]["from"] == '"Layanan BCA" <noreply@bca-verifikasi.example>'
        or body["email"]["from_domain"] == "bca-verifikasi.example"
    )


def test_analyze_email_wrong_extension_415(client):
    r = client.post("/api/v1/analyze/email", files={"file": ("note.txt", b"hello", "text/plain")})
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "unsupported_media_type"


def test_analyze_email_terlalu_besar_413(client):
    big = b"x" * (2_097_152 + 10)
    r = client.post("/api/v1/analyze/email", files={"file": ("big.eml", big, "message/rfc822")})
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "file_too_large"


def test_analyze_email_kosong_422(client):
    r = client.post("/api/v1/analyze/email", files={"file": ("empty.eml", b"", "message/rfc822")})
    assert r.status_code == 422


def test_scan_tersimpan_ke_db(client):
    client.post("/api/v1/analyze/message", json={"text": "hadiah undian menang"})
    r = client.get("/api/v1/scans")
    assert r.status_code == 200
    assert r.json()["total"] >= 1
