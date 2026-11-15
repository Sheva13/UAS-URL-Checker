"""Runtime ML — KONTAK antar Backend (A) dan ML (B).

Ini sengaja dibuat sebagai *stub* di sisi A. Tim ML (B) yang mengisi model
sungguhan. Kontrak yang disepakati (lihat STATUS.md & 07_ML_PLAN.md §6):

    get_ml_runtime().predict_url(url)   -> float|None   (probabilitas phishing 0..1)
    get_ml_runtime().predict_text(text) -> float|None

- Mengembalikan ``None`` bila model belum tersedia -> scanner tetap jalan
  dengan ``ml.available=false`` (fallback sesuai AC T3.4).
- A cukup memanggil interface ini; B boleh mengganti isi implementasi tanpa
  mengubah kode scoring/route.
"""

import logging
from pathlib import Path

log = logging.getLogger(__name__)

_ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "ml" / "artifacts"


class MlRuntime:
    """Pembungkus model ML. Default: tidak tersedia (None)."""

    def __init__(self) -> None:
        self.available = False
        self.url_version: str | None = None
        self.text_version: str | None = None
        self._url_model = None
        self._text_model = None

    def predict_url(self, url: str) -> float | None:
        """Probabilitas phishing untuk URL, atau None bila model tak tersedia."""
        if not self.available or self._url_model is None:
            return None
        try:
            import joblib  # noqa: F401  (disediakan oleh tim ML)

            from app.analyzers.features import extract_url_features

            feats = extract_url_features(url)
            row = [list(feats.values())]
            proba = self._url_model.predict_proba(row)[0]
            return float(proba[1])
        except Exception as exc:  # jangan sampai ML menjatuhkan request
            log.warning("predict_url gagal: %s", exc)
            return None

    def predict_text(self, text: str) -> float | None:
        """Probabilitas phishing untuk teks, atau None bila model tak tersedia."""
        if not self.available or self._text_model is None:
            return None
        try:
            proba = self._text_model.predict_proba([text or ""])[0]
            return float(proba[1])
        except Exception as exc:
            log.warning("predict_text gagal: %s", exc)
            return None


_singleton: MlRuntime | None = None


def _try_load() -> MlRuntime:
    """Coba muat artefak model bila ada. Gagal = tetap jalan (available=False)."""
    rt = MlRuntime()
    try:
        import joblib  # noqa: F401
    except Exception:
        return rt  # joblib belum ada (tim ML belum pasang) -> model unavailable
    try:
        url_path = _ARTIFACTS_DIR / "url_model.pkl"
        text_path = _ARTIFACTS_DIR / "text_model.pkl"
        if url_path.exists():
            rt._url_model = joblib.load(url_path)
            rt.url_version = "loaded"
        if text_path.exists():
            rt._text_model = joblib.load(text_path)
            rt.text_version = "loaded"
        rt.available = rt._url_model is not None or rt._text_model is not None
    except Exception as exc:
        log.warning("Gagal memuat model ML: %s", exc)
        return MlRuntime()
    return rt


def get_ml_runtime() -> MlRuntime:
    """Singleton runtime ML (dimuat sekali; aman dibaca berkali-kali)."""
    global _singleton
    if _singleton is None:
        _singleton = _try_load()
    return _singleton
