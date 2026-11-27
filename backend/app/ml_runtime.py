"""Runtime ML — memuat model URL & teks dan menyediakan prediksi.

Kontrak yang dipakai analyzer/scoring:

    get_ml_runtime().predict_url(url)   -> float | None   (probabilitas phishing 0..1)
    get_ml_runtime().predict_text(text) -> float | None

``None`` berarti model terkait tidak tersedia (belum dilatih, checksum salah,
atau file rusak) sehingga scanner tetap berjalan dengan fallback rule+intel.

Keamanan: hanya artefak buatan sendiri yang dimuat, dan hanya setelah SHA-256
cocok dengan ``checksums.txt`` (lihat 07_ML_PLAN.md §6).
"""

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from app.analyzers.features import url_feature_vector
from app.core.config import get_settings

log = logging.getLogger(__name__)

_DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "ml" / "artifacts"
_URL_MODEL_FILE = "url_model.pkl"
_TEXT_MODEL_FILE = "text_model.pkl"
_METRICS_FILE = "metrics.json"
_CHECKSUMS_FILE = "checksums.txt"


def _artifacts_dir() -> Path:
    """Lokasi artefak: env ``ML_ARTIFACTS_DIR`` bila diisi, selain itu default."""
    configured = (get_settings().ml_artifacts_dir or "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return _DEFAULT_ARTIFACTS_DIR


def _sha256(path: Path) -> str:
    """Hitung SHA-256 file tanpa membaca seluruh isi ke memori."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_checksums(path: Path) -> dict[str, str]:
    """Parse ``checksums.txt`` berformat ``<sha256>  <nama-file>`` per baris."""
    checksums: dict[str, str] = {}
    with open(path, encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 2:
                log.warning("Baris checksums.txt tidak valid: %r", line)
                continue
            checksum, filename = parts
            checksums[filename.lstrip("*")] = checksum.lower()
    return checksums


def _load_metrics(path: Path) -> dict[str, Any]:
    """Baca metrics.json; file hilang/rusak tidak boleh menjatuhkan aplikasi."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Gagal membaca %s: %s", path, exc)
        return {}
    return data if isinstance(data, dict) else {}


def _positive_probability(model: Any, samples: list) -> float:
    """Ambil probabilitas kelas positif (label 1) dari ``predict_proba``."""
    proba = model.predict_proba(samples)[0]
    classes = list(getattr(model, "classes_", []))
    if 1 in classes:
        index = classes.index(1)
    elif len(proba) == 2:
        index = 1
    else:
        index = 0
    return float(proba[index])


class MlRuntime:
    """Pembungkus model ML. Default: tidak tersedia (semua prediksi ``None``)."""

    def __init__(self) -> None:
        self.url_available = False
        self.text_available = False
        self.url_version: str | None = None
        self.text_version: str | None = None
        self.url_info: dict[str, Any] | None = None
        self.text_info: dict[str, Any] | None = None
        self._url_model = None
        self._text_model = None

    @property
    def available(self) -> bool:
        """True bila minimal satu model berhasil dimuat."""
        return self.url_available or self.text_available

    @classmethod
    def load(cls, artifacts_dir: Path | None = None) -> "MlRuntime":
        """Muat artefak dari direktori (default: ``ML_ARTIFACTS_DIR``).

        Model hanya dimuat bila checksum cocok. Model yang gagal diverifikasi
        dilewati; model lain tetap bisa dipakai.
        """
        runtime = cls()
        directory = artifacts_dir or _artifacts_dir()
        checksums_path = directory / _CHECKSUMS_FILE

        if not checksums_path.exists():
            artifacts = [directory / _URL_MODEL_FILE, directory / _TEXT_MODEL_FILE]
            if any(path.exists() for path in artifacts):
                log.warning(
                    "Artefak ML ada tetapi %s tidak ditemukan; model tidak dimuat.",
                    checksums_path,
                )
            return runtime

        try:
            checksums = _load_checksums(checksums_path)
        except OSError as exc:
            log.warning("Gagal membaca checksums ML: %s", exc)
            return runtime

        metrics = _load_metrics(directory / _METRICS_FILE)
        runtime._load_model(directory, _URL_MODEL_FILE, checksums, "url", metrics)
        runtime._load_model(directory, _TEXT_MODEL_FILE, checksums, "text", metrics)
        return runtime

    def _load_model(
        self,
        directory: Path,
        filename: str,
        checksums: dict[str, str],
        kind: str,
        metrics: dict[str, Any],
    ) -> None:
        """Verifikasi checksum lalu muat satu model; gagal = lewati model ini."""
        path = directory / filename
        if not path.exists():
            log.warning("Model ML %s tidak ditemukan: %s", kind, path)
            return

        expected = checksums.get(filename)
        if not expected:
            log.warning(
                "Checksum untuk %s tidak ada di checksums.txt; model tidak dimuat.",
                filename,
            )
            return

        actual = _sha256(path)
        if actual != expected:
            log.warning(
                "Checksum %s tidak cocok (expected %s, actual %s); model ditolak.",
                filename,
                expected,
                actual,
            )
            return

        try:
            import joblib

            model = joblib.load(path)
        except Exception as exc:  # artefak rusak/versi tidak cocok tidak boleh fatal
            log.warning("Gagal memuat %s: %s", path, exc)
            return

        if not hasattr(model, "predict_proba"):
            log.warning("Model %s tidak memiliki predict_proba; dilewati.", path)
            return

        info = metrics.get(kind)
        info = info if isinstance(info, dict) else {}
        version = info.get("version") or "unknown"

        if kind == "url":
            self._url_model = model
            self.url_available = True
            self.url_version = str(version)
            self.url_info = info
        else:
            self._text_model = model
            self.text_available = True
            self.text_version = str(version)
            self.text_info = info
        log.info("Model ML %s dimuat (versi %s).", kind, version)

    @staticmethod
    def _public_info(
        info: dict[str, Any] | None, available: bool, version: str | None
    ) -> dict[str, Any] | None:
        """Bentuk info model untuk ``/model/info``; ``None`` bila tidak tersedia."""
        if not available:
            return None
        data = dict(info or {})
        data["version"] = version or str(data.get("version") or "unknown")

        trained_on = data.get("trained_on")
        if trained_on is not None and not isinstance(trained_on, str):
            data["trained_on"] = str(trained_on)

        dataset = data.get("dataset")
        if isinstance(dataset, str):
            data["dataset"] = {"source": dataset}
        elif dataset is not None and not isinstance(dataset, dict):
            data["dataset"] = None

        metrics = data.get("metrics")
        if metrics is not None and not isinstance(metrics, dict):
            data["metrics"] = None

        data.setdefault("trained_on", None)
        data.setdefault("dataset", None)
        data.setdefault("metrics", None)
        return data

    def model_info(self) -> dict[str, dict[str, Any] | None]:
        """Info publik model untuk endpoint ``GET /model/info``."""
        return {
            "url_model": self._public_info(self.url_info, self.url_available, self.url_version),
            "text_model": self._public_info(self.text_info, self.text_available, self.text_version),
        }

    def predict_url(self, url: str) -> float | None:
        """Probabilitas phishing untuk URL, atau ``None`` bila model tak tersedia."""
        if not self.url_available or self._url_model is None:
            return None
        try:
            return _positive_probability(self._url_model, [url_feature_vector(url)])
        except Exception as exc:  # jangan sampai ML menjatuhkan request
            log.warning("predict_url gagal: %s", exc)
            return None

    def predict_text(self, text: str) -> float | None:
        """Probabilitas phishing untuk teks, atau ``None`` bila model tak tersedia."""
        if not self.text_available or self._text_model is None:
            return None
        try:
            return _positive_probability(self._text_model, [text or ""])
        except Exception as exc:  # jangan sampai ML menjatuhkan request
            log.warning("predict_text gagal: %s", exc)
            return None


_singleton: MlRuntime | None = None


def get_ml_runtime() -> MlRuntime:
    """Singleton runtime ML (dimuat sekali saat pertama dipakai)."""
    global _singleton
    if _singleton is None:
        _singleton = MlRuntime.load()
    return _singleton


def reset_ml_runtime() -> None:
    """Kosongkan cache runtime (dipakai test setelah env/artefak berubah)."""
    global _singleton
    _singleton = None
