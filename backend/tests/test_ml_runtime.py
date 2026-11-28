"""Test T3.4: runtime ML — checksum, fallback, dan prediksi.

Sebagian besar test memakai model kecil buatan test (bukan model produksi),
sehingga cepat dan tidak bergantung pada dataset. Satu test memuat artefak
produksi asli untuk memastikan checksum dan prediksi end-to-end tetap valid.
"""

import hashlib
import json
from pathlib import Path

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app import ml_runtime
from app.analyzers.features import url_feature_vector
from app.ml_runtime import MlRuntime


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _url_model() -> RandomForestClassifier:
    samples = [
        url_feature_vector("https://www.google.com/"),
        url_feature_vector("http://bca-verifikasi-akun.example/login"),
    ]
    return RandomForestClassifier(n_estimators=3, random_state=0).fit(samples, [0, 1])


def _text_model() -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer()),
            ("clf", LogisticRegression(max_iter=200)),
        ]
    ).fit(["halo biasa", "klik hadiah sekarang"], [0, 1])


def _metrics() -> dict:
    return {
        "url": {
            "version": "url-test",
            "trained_on": "2026-11-27",
            "dataset": {"source": "test", "n_train": 2, "n_test": 1},
            "metrics": {"precision": 1.0, "recall": 1.0, "f1": 1.0, "roc_auc": 1.0},
        },
        "text": {
            "version": "text-test",
            "trained_on": "2026-11-27",
            "dataset": {"source": "test", "n_train": 2, "n_test": 1},
            "metrics": {"precision": 1.0, "recall": 1.0, "f1": 1.0},
        },
    }


def _write_artifacts(
    directory: Path,
    *,
    url_model=None,
    text_model=None,
    metrics: dict | None = None,
    checksums: bool = True,
) -> None:
    if url_model is not None:
        joblib.dump(url_model, directory / "url_model.pkl")
    if text_model is not None:
        joblib.dump(text_model, directory / "text_model.pkl")
    (directory / "metrics.json").write_text(
        json.dumps(metrics if metrics is not None else _metrics()), encoding="utf-8"
    )
    if checksums:
        lines = []
        for name in ("url_model.pkl", "text_model.pkl"):
            path = directory / name
            if path.exists():
                lines.append(f"{_sha256(path)}  {name}")
        (directory / "checksums.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_tanpa_artefak_semua_none(tmp_path):
    runtime = MlRuntime.load(tmp_path)

    assert runtime.available is False
    assert runtime.url_available is False
    assert runtime.text_available is False
    assert runtime.predict_url("http://example.test/") is None
    assert runtime.predict_text("halo") is None
    assert runtime.model_info() == {"url_model": None, "text_model": None}


def test_artefak_valid_memuat_dan_memprediksi(tmp_path):
    _write_artifacts(tmp_path, url_model=_url_model(), text_model=_text_model())

    runtime = MlRuntime.load(tmp_path)

    assert runtime.available is True
    assert runtime.url_available is True
    assert runtime.text_available is True
    assert runtime.url_version == "url-test"
    assert runtime.text_version == "text-test"

    url_probability = runtime.predict_url("http://bca-verifikasi-akun.example/login")
    text_probability = runtime.predict_text("klik hadiah sekarang")
    assert url_probability is not None and 0.0 <= url_probability <= 1.0
    assert text_probability is not None and 0.0 <= text_probability <= 1.0

    info = runtime.model_info()
    assert info["url_model"]["version"] == "url-test"
    assert info["url_model"]["metrics"]["f1"] == 1.0
    assert info["text_model"]["version"] == "text-test"


def test_checksum_salah_hanya_menolak_model_itu(tmp_path):
    _write_artifacts(tmp_path, url_model=_url_model(), text_model=_text_model())
    url_path = tmp_path / "url_model.pkl"
    url_path.write_bytes(url_path.read_bytes() + b"rusak")

    runtime = MlRuntime.load(tmp_path)

    assert runtime.url_available is False
    assert runtime.text_available is True
    assert runtime.predict_url("http://example.test/") is None
    assert runtime.predict_text("klik hadiah sekarang") is not None


def test_checksums_hilang_model_tidak_dimuat(tmp_path):
    _write_artifacts(tmp_path, url_model=_url_model(), text_model=_text_model())
    (tmp_path / "checksums.txt").unlink()

    runtime = MlRuntime.load(tmp_path)

    assert runtime.available is False
    assert runtime.predict_url("http://example.test/") is None
    assert runtime.predict_text("halo") is None


def test_model_parsial_tetap_berfungsi(tmp_path):
    _write_artifacts(tmp_path, url_model=_url_model())

    runtime = MlRuntime.load(tmp_path)

    assert runtime.url_available is True
    assert runtime.text_available is False
    assert runtime.predict_url("http://example.test/") is not None
    assert runtime.predict_text("halo") is None
    assert runtime.model_info()["text_model"] is None


def test_metrics_hilang_versi_unknown(tmp_path):
    _write_artifacts(tmp_path, url_model=_url_model())
    (tmp_path / "metrics.json").unlink()

    runtime = MlRuntime.load(tmp_path)

    assert runtime.url_available is True
    assert runtime.url_version == "unknown"
    assert runtime.model_info()["url_model"]["metrics"] is None


def test_get_ml_runtime_memakai_direktori_artefak(tmp_path, monkeypatch):
    _write_artifacts(tmp_path, url_model=_url_model())
    monkeypatch.setattr(ml_runtime, "_artifacts_dir", lambda: tmp_path)
    ml_runtime.reset_ml_runtime()

    try:
        runtime = ml_runtime.get_ml_runtime()
        assert runtime.url_available is True
        assert ml_runtime.get_ml_runtime() is runtime  # singleton
    finally:
        ml_runtime.reset_ml_runtime()


def test_artefak_produksi_lolos_checksum_dan_bisa_prediksi():
    artifacts = Path(__file__).resolve().parent.parent / "ml" / "artifacts"
    runtime = MlRuntime.load(artifacts)

    assert runtime.url_available is True
    assert runtime.text_available is True
    assert runtime.url_version != "unknown"
    assert runtime.text_version != "unknown"

    checksums: dict[str, str] = {}
    for line in (artifacts / "checksums.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            checksum, name = line.split()
            checksums[name] = checksum

    for name in ("url_model.pkl", "text_model.pkl"):
        path = artifacts / name
        assert path.stat().st_size < 25 * 1024 * 1024
        assert checksums[name] == _sha256(path)

    phishing = runtime.predict_text("Klik tautan verifikasi akun Anda sekarang atau akun diblokir.")
    normal = runtime.predict_text("Rapat tim dijadwalkan besok pukul 10.00 di ruang rapat.")
    assert phishing is not None and phishing > 0.5
    assert normal is not None and normal < 0.5
    assert runtime.predict_url("https://bca-verifikasi.example/login") is not None
