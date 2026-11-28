"""Test logika pipeline ML (tanpa training model besar)."""

import http.client
import json
import urllib.error

import numpy as np
import pytest
from sklearn.dummy import DummyClassifier

from ml.generate_text_id import (
    LEGIT_GROUPS,
    PHISHING_GROUPS,
    generate_records,
)
from ml.prepare_data import (
    EMAIL_SOURCES,
    SourceStats,
    TextRecord,
    _url_key,
    dedupe_text,
    download_file,
    load_indonesian,
    normalize_url,
    split_text,
)
from ml.train import (
    _positive_proba,
    binary_metrics,
    choose_threshold,
    save_model,
    update_metrics,
)


def test_enron_dan_ling_tidak_dipakai():
    # Body kedua CSV sudah tokenized, berbeda dari input runtime yang mentah.
    names = {name for name, _ in EMAIL_SOURCES}
    assert "Enron" not in names
    assert "Ling" not in names


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("example.com/login", "http://example.com/login"),
        ("  HTTPS://Example.COM/Path?q=1#frag  ", "HTTPS://Example.COM/Path?q=1#frag"),
        (
            "example.com/redirect?next=https://evil.example",
            "http://example.com/redirect?next=https://evil.example",
        ),
        ("https://example.com", "https://example.com"),
    ],
)
def test_normalize_url_mengikuti_analyzer(raw, expected):
    assert normalize_url(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "http://127.0.0.1/x",
        "http://localhost/x",
        "http://[::1]/x",
        "ftp://example.com/file",
        "https://example.com:99999/",
        "javascript:alert(1)",
    ],
)
def test_normalize_url_menolak_input_tidak_aman(raw):
    assert normalize_url(raw) is None


def test_url_key_menormalkan_skema_dan_host():
    assert _url_key("HTTPS://Example.COM/Path#f") == _url_key("https://example.com/Path#f")
    assert _url_key("https://example.com") != _url_key("https://example.com/")


def test_dedupe_text_membuang_duplikat_dan_konflik():
    stats = {"a": SourceStats(), "b": SourceStats()}
    records = [
        TextRecord("Hello   World", 1, "a", "en", sources=["a"]),
        TextRecord("hello world", 1, "b", "en", sources=["b"]),
        TextRecord("Hello World", 0, "a", "en", sources=["a"]),
        TextRecord("   ", 1, "a", "en", sources=["a"]),
        TextRecord("Pesan lain", 0, "b", "en", sources=["b"]),
    ]
    kept, conflicts = dedupe_text(records, stats)
    assert conflicts == 1
    assert [record.text for record in kept] == ["Pesan lain"]
    assert stats["a"].duplicate == 1
    assert stats["b"].duplicate == 1


def test_split_text_deterministik_dan_total():
    records = [
        TextRecord(f"teks unik {i}", i % 2, "src", "en", sources=["src"]) for i in range(2000)
    ]
    unique, conflicts = dedupe_text(records, {})
    assert conflicts == 0

    splits = split_text(unique, seed=42)
    counts = {name: len(items) for name, items in splits.items()}
    assert sum(counts.values()) == 2000
    assert counts["train"] > counts["val"] > 0
    assert counts["test"] > 0
    assert [r.record_id for r in splits["train"]] == [
        r.record_id for r in split_text(unique, seed=42)["train"]
    ]


def test_load_indonesian_menolak_tipe_salah(tmp_path):
    path = tmp_path / "text_id.jsonl"
    path.write_text(
        "\n".join(
            [
                json.dumps({"text": None, "label": 0}),
                json.dumps({"text": "pesan valid", "label": 1}),
                json.dumps({"text": "label salah", "label": "1"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    stats = {"id_synthetic": SourceStats()}
    records = load_indonesian(path, stats)
    assert len(records) == 1
    assert records[0].text == "pesan valid"
    assert stats["id_synthetic"].invalid_text == 1
    assert stats["id_synthetic"].invalid_label == 1


def test_load_indonesian_membaca_group(tmp_path):
    path = tmp_path / "text_id.jsonl"
    path.write_text(
        json.dumps({"text": "Pesan uji", "label": 1, "group": "phish_uji"}) + "\n",
        encoding="utf-8",
    )
    records = load_indonesian(path, {"id_synthetic": SourceStats()})
    assert records[0].group == "phish_uji"


def test_generate_text_id_seimbang_unik_dan_aman():
    records = generate_records(720, seed=42)
    assert len(records) == 720
    assert sum(record["label"] == 1 for record in records) == 360
    assert sum(record["label"] == 0 for record in records) == 360
    assert len({record["text"] for record in records}) == 720
    assert len({record["group"] for record in records}) == (
        len(PHISHING_GROUPS) + len(LEGIT_GROUPS)
    )
    for record in records:
        assert "{" not in record["text"] and "}" not in record["text"]
        for token in record["text"].split():
            if token.startswith(("http://", "https://")):
                assert ".example" in token


def test_generate_text_id_deterministik():
    first = generate_records(200, seed=7)
    second = generate_records(200, seed=7)
    assert first == second
    assert generate_records(200, seed=8) != first


def test_split_text_tidak_membocorkan_group():
    records = []
    for index in range(40):
        group = f"grup_{index:02d}"
        for variant in range(10):
            records.append(
                TextRecord(
                    f"teks {group} varian {variant}",
                    index % 2,
                    "id_synthetic",
                    "id",
                    group=group,
                    sources=["id_synthetic"],
                )
            )

    splits = split_text(records, seed=42)
    locations: dict[str, set[str]] = {}
    for name, items in splits.items():
        for record in items:
            locations.setdefault(record.group, set()).add(name)

    assert sum(len(items) for items in splits.values()) == len(records)
    assert all(len(names) == 1 for names in locations.values())
    assert all(record.group for items in splits.values() for record in items)


@pytest.mark.parametrize(("constant", "expected"), [(0, 0.0), (1, 1.0)])
def test_positive_proba_model_satu_kelas(constant, expected):
    model = DummyClassifier(strategy="constant", constant=constant)
    model.fit([[0.0], [1.0]], [constant, constant])
    proba = _positive_proba(model, [[0.0], [1.0]])
    assert np.allclose(proba, expected)


def test_binary_metrics_dan_threshold_satu_kelas():
    y_true = np.array([0, 1, 1, 0])
    proba = np.array([0.1, 0.9, 0.4, 0.2])
    metrics = binary_metrics(y_true, proba, 0.5)
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 0.5
    assert metrics["f1"] == 0.666667
    assert metrics["confusion"] == {"tn": 2, "fp": 0, "fn": 1, "tp": 1}

    assert choose_threshold(np.array([1, 1, 1]), np.array([0.2, 0.6, 0.9])) == 0.5
    single = binary_metrics(np.array([1, 1]), np.array([0.7, 0.2]), 0.5)
    assert single["roc_auc"] is None
    assert single["pr_auc"] is None


def test_save_model_menolak_artefak_lebih_dari_batas(tmp_path, monkeypatch):
    monkeypatch.setattr("ml.train.MAX_ARTIFACT_BYTES", 1)
    model = DummyClassifier(strategy="constant", constant=0)
    model.fit([[0.0], [1.0]], [0, 0])

    with pytest.raises(SystemExit):
        save_model(model, tmp_path / "model.pkl")
    assert not (tmp_path / "model.pkl").exists()
    assert not (tmp_path / "model.pkl.tmp").exists()


def test_update_metrics_mencadangkan_file_rusak(tmp_path):
    metrics_path = tmp_path / "metrics.json"
    metrics_path.write_text("{bukan json", encoding="utf-8")

    update_metrics(tmp_path, "text", {"version": "text-test"})

    data = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert data["text"]["version"] == "text-test"
    assert list(tmp_path.glob("metrics.json.corrupt-*"))


def test_download_file_mencoba_ulang_gangguan_sementara(tmp_path, monkeypatch):
    calls = []

    def fake_download(url, tmp, timeout):
        calls.append(url)
        if len(calls) < 3:
            raise urllib.error.URLError(OSError(-3, "Temporary failure in name resolution"))
        tmp.write_bytes(b"isi dataset")

    monkeypatch.setattr("ml.prepare_data._download_once", fake_download)
    monkeypatch.setattr("ml.prepare_data.time.sleep", lambda _seconds: None)

    destination = tmp_path / "data.txt"
    download_file("https://example.com/data.txt", destination)

    assert len(calls) == 3
    assert destination.read_bytes() == b"isi dataset"
    assert not (tmp_path / "data.txt.part").exists()


def test_download_file_tidak_mengulang_http_4xx(tmp_path, monkeypatch):
    calls = []

    def fake_download(url, tmp, timeout):
        calls.append(url)
        raise urllib.error.HTTPError(url, 404, "Not Found", None, None)

    monkeypatch.setattr("ml.prepare_data._download_once", fake_download)
    monkeypatch.setattr("ml.prepare_data.time.sleep", lambda _seconds: None)

    with pytest.raises(SystemExit):
        download_file("https://example.com/missing.txt", tmp_path / "missing.txt")

    assert len(calls) == 1
    assert not (tmp_path / "missing.txt.part").exists()


def test_download_file_mencoba_ulang_unduhan_terputus(tmp_path, monkeypatch):
    calls = []

    def fake_download(url, tmp, timeout):
        calls.append(url)
        tmp.write_bytes(b"separuh")
        if len(calls) == 1:
            raise http.client.IncompleteRead(b"separuh", 100)
        tmp.write_bytes(b"lengkap")

    monkeypatch.setattr("ml.prepare_data._download_once", fake_download)
    monkeypatch.setattr("ml.prepare_data.time.sleep", lambda _seconds: None)

    destination = tmp_path / "data.txt"
    download_file("https://example.com/data.txt", destination)

    assert len(calls) == 2
    assert destination.read_bytes() == b"lengkap"


def test_download_file_mencoba_ulang_unduhan_kosong(tmp_path, monkeypatch):
    calls = []

    def fake_download(url, tmp, timeout):
        calls.append(url)
        tmp.write_bytes(b"" if len(calls) == 1 else b"isi")

    monkeypatch.setattr("ml.prepare_data._download_once", fake_download)
    monkeypatch.setattr("ml.prepare_data.time.sleep", lambda _seconds: None)

    destination = tmp_path / "data.txt"
    download_file("https://example.com/data.txt", destination)

    assert len(calls) == 2
    assert destination.read_bytes() == b"isi"
