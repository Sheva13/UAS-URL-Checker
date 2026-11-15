"""Analyzer pesan teks (T4.1): rule `MSG_*` + ekstraksi URL.

Semua pencocokan kata kunci memakai substring `in` (bukan regex kompleks) untuk
menghindari ReDoS pada teks panjang (5000 karakter). ID & bobot sesuai katalog
`03_ARCHITECTURE.md §5`.
"""

import json
import re
from pathlib import Path

from app.analyzers.base import AnalyzerResult, Indicator

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_keywords() -> dict:
    with open(_DATA_DIR / "keywords_id_en.json", encoding="utf-8") as fh:
        return json.load(fh)


_KW = _load_keywords()

# Regex URL sederhana dan aman (tanpa backtracking catastrophik).
_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)


def extract_urls_from_text(text: str, limit: int = 10) -> list[str]:
    """Ambil URL http(s) unik dari teks (urutan dipertahankan, dibatasi `limit`)."""
    if not text:
        return []
    found = _URL_RE.findall(text)
    # buang tanda baca penutup yang ikut tertangkap
    cleaned = [u.rstrip(".,;:!?") for u in found]
    uniq = list(dict.fromkeys(u for u in cleaned if u))
    return uniq[:limit]


def _has_any(lower_text: str, phrases: list[str]) -> bool:
    return any(p in lower_text for p in phrases)


def _ind(code, severity, weight, title, description) -> Indicator:
    return Indicator(
        code=code,
        category="message",
        severity=severity,
        weight=weight,
        title=title,
        description=description,
    )


def analyze_message_rules(text: str) -> AnalyzerResult:
    """Terapkan rule MSG_* berbasis kata kunci pada teks pesan."""
    tl = (text or "").lower()
    urls = extract_urls_from_text(text)
    inds: list[Indicator] = []

    if _has_any(tl, _KW["msg_urgency"]):
        inds.append(
            _ind(
                "MSG_URGENCY",
                "medium",
                12,
                "Desakan/waktu mendesak",
                "Pesan menekan penerima agar bertindak cepat.",
            )
        )
    if _has_any(tl, _KW["msg_otp_request"]):
        inds.append(
            _ind(
                "MSG_OTP_REQUEST",
                "high",
                30,
                "Meminta OTP/PIN/password",
                "Pesan meminta kode rahasia (OTP/PIN/CVV/password).",
            )
        )
    if _has_any(tl, _KW["msg_prize"]):
        inds.append(
            _ind(
                "MSG_PRIZE",
                "medium",
                15,
                "Janji hadiah/undian",
                "Pesan menjanjikan hadiah atau kemenangan undian.",
            )
        )
    if _has_any(tl, _KW["msg_parcel"]) and urls:
        inds.append(
            _ind(
                "MSG_PARCEL",
                "medium",
                15,
                "Modus paket/kurir + tautan",
                "Pesan berpura-pura soal paket dan menyertakan tautan.",
            )
        )
    if _has_any(tl, _KW["msg_authority"]):
        inds.append(
            _ind(
                "MSG_AUTHORITY",
                "medium",
                10,
                "Mengaku pihak berwenang",
                "Pesan mengaku dari bank/OJK/polisi/pajak/kurir.",
            )
        )
    if _has_any(tl, _KW["msg_apk"]):
        inds.append(
            _ind(
                "MSG_APK",
                "high",
                30,
                "Mengajak pasang aplikasi/APK",
                "Pesan meminta mengunduh atau memasang aplikasi/APK.",
            )
        )
    if _has_any(tl, _KW["msg_fear_threat"]):
        inds.append(
            _ind(
                "MSG_FEAR_THREAT",
                "medium",
                12,
                "Ancaman/blokir/denda",
                "Pesan memakai ancaman blokir, denda, atau hukum.",
            )
        )
    if _has_any(tl, _KW["msg_prompt_injection"]):
        inds.append(
            _ind(
                "MSG_PROMPT_INJECTION",
                "high",
                15,
                "Upaya prompt injection",
                "Pesan memuat instruksi untuk 'menjinakkan' AI.",
            )
        )

    # URL pendek (shortener) di dalam pesan.
    if urls:
        from app.analyzers.features import is_shortener_url

        if any(is_shortener_url(u) for u in urls):
            inds.append(
                _ind(
                    "MSG_SHORT_URL",
                    "medium",
                    10,
                    "Tautan pemendek",
                    "Pesan memuat URL pendek (tujuan disembunyikan).",
                )
            )

    return AnalyzerResult(indicators=inds)
