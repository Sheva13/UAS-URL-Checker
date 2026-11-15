"""Test T1.4: riwayat, detail, hapus, statistik, ekspor (PostgreSQL)."""


def _create(client, text="Paket tertahan bayar di http://bit.ly/x"):
    r = client.post("/api/v1/analyze/message", json={"text": text})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_list_dan_detail(client):
    sid = _create(client)
    lst = client.get("/api/v1/scans").json()
    assert lst["total"] >= 1
    assert any(item["id"] == sid for item in lst["items"])

    detail = client.get(f"/api/v1/scans/{sid}")
    assert detail.status_code == 200
    assert detail.json()["id"] == sid


def test_filter_type(client):
    _create(client)
    r = client.get("/api/v1/scans", params={"type": "message"})
    assert r.status_code == 200
    assert all(i["type"] == "message" for i in r.json()["items"])


def test_paginasi(client):
    for _ in range(3):
        _create(client)
    r = client.get("/api/v1/scans", params={"limit": 2, "offset": 0})
    assert len(r.json()["items"]) <= 2


def test_stats(client):
    _create(client)
    r = client.get("/api/v1/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 1
    assert set(body["by_verdict"]) == {"safe", "suspicious", "phishing"}
    assert set(body["by_type"]) == {"url", "email", "message"}


def test_hapus_scan_204_lalu_404(client):
    sid = _create(client)
    r = client.delete(f"/api/v1/scans/{sid}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/scans/{sid}").status_code == 404


def test_hapus_tidak_ada_404(client):
    r = client.delete("/api/v1/scans/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404


def test_ekspor_json(client):
    sid = _create(client)
    r = client.get(f"/api/v1/scans/{sid}/export", params={"format": "json"})
    assert r.status_code == 200
    assert "attachment" in r.headers.get("content-disposition", "")
    assert r.json()["id"] == sid


def test_ekspor_format_tak_didukung_422(client):
    sid = _create(client)
    r = client.get(f"/api/v1/scans/{sid}/export", params={"format": "pdf"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_cascade_hapus_indikator(client, db_session):
    """Setelah delete, indikator & extracted_urls ikut hilang (cascade DB)."""
    from sqlalchemy import text

    sid = _create(client)  # message dg URL -> punya extracted_urls
    client.delete(f"/api/v1/scans/{sid}")
    remaining = db_session.execute(
        text("SELECT count(*) FROM extracted_urls WHERE scan_id = :s"), {"s": sid}
    ).scalar()
    assert remaining == 0
