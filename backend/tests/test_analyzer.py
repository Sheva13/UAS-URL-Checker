"""Test T2.6/T4.2/T4.5: orkestrasi analyzer — regresi temuan reviewer.

Fokus:
1. Rumus `ml_score` email = 0.6·teks + 0.4·(skor ML URL tertinggi) (03_ARCHITECTURE §4).
2. Indikator intel hasil analisis URL yang diekstrak HARUS ikut dihitung di skor
   pesan/email (tidak boleh dianggap "intel tidak tersedia").
"""

import pytest

from app import analyzer
from app.analyzers.base import AnalyzerResult, Indicator
from app.core.config import Settings


class FakeMl:
    """Runtime ML palsu untuk menguji rumus tanpa model sungguhan."""

    available = True
    url_version = "url-test"
    text_version = "text-test"

    def __init__(self, text_p=None, url_p=None):
        self._text_p = text_p
        self._url_p = url_p

    def predict_url(self, url: str):
        return self._url_p

    def predict_text(self, text: str):
        return self._text_p


def test_email_ml_formula_gabungan_teks_dan_url():
    """0.6·teks + 0.4·url = 0.6·0.2 + 0.4·0.8 = 0.44 -> skor ML 44.0."""
    settings = Settings(_env_file=None, enable_active_checks=False)
    ml = FakeMl(text_p=0.2, url_p=0.8)
    raw = b"From: a@b.example\r\nSubject: hi\r\n\r\nKlik http://x.example/login sekarang\r\n"
    draft = analyzer.scan_email(raw, settings=settings, ml=ml)
    assert draft.ml_info["probability"] == pytest.approx(0.44)
    assert draft.scores["ml"] == pytest.approx(44.0)


def test_email_ml_formula_saat_hanya_teks_tersedia():
    """Bila ML URL tidak ada, ml_score jatuh ke nilai teks (tidak dianggap 0)."""
    settings = Settings(_env_file=None, enable_active_checks=False)
    ml = FakeMl(text_p=0.3, url_p=None)
    raw = b"From: a@b.example\r\nSubject: hi\r\n\r\nHalo\r\n"
    draft = analyzer.scan_email(raw, settings=settings, ml=ml)
    assert draft.ml_info["probability"] == pytest.approx(0.3)


def test_intel_ikut_dihitung_di_skor_pesan(monkeypatch):
    """Indikator intel dari URL ekstrak harus menyumbang komponen 'intel' di skor."""
    settings = Settings(_env_file=None, enable_active_checks=True)
    ml = FakeMl(text_p=None, url_p=None)

    # Paksa URL 'aman' lolos SSRF, dan intel mengembalikan satu indikator intel.
    monkeypatch.setattr(analyzer.safe_net, "check_url_safety", lambda url, **k: True)
    fake_intel = AnalyzerResult(
        indicators=[
            Indicator(
                code="URL_DOMAIN_AGE_NEW",
                category="intel",
                severity="high",
                weight=25,
                title="Domain baru",
                description="umur < 30 hari",
            )
        ]
    )
    monkeypatch.setattr(analyzer.intel_analyzer, "analyze_intel", lambda url, **k: fake_intel)

    draft = analyzer.scan_message("cek http://suspicious.example/login", settings=settings, ml=ml)
    # Sebelum perbaikan ini bernilai None (intel_available dipaksa False).
    assert draft.scores["intel"] is not None
    assert draft.scores["intel"] == pytest.approx(25.0)
