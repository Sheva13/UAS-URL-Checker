"""Orkestrasi analisis (T2.6/T4.2/T4.5): gabungkan analyzer -> skoring -> draft.

Modul ini TIDAK menyentuh DB secara langsung untuk menyimpan; ia menghasilkan
`ScanDraft` yang kemudian disimpan oleh `db/crud.py`. Semua akses jaringan lewat
`safe_net`/`intel` (yang bisa di-mock pada test).
"""

import time
from dataclasses import dataclass, field

from app.analyzers import email as email_analyzer
from app.analyzers import intel as intel_analyzer
from app.analyzers import text as text_analyzer
from app.analyzers.base import Indicator
from app.analyzers.features import extract_url_features
from app.analyzers.url import analyze_url_rules
from app.core import safe_net
from app.core.config import Settings
from app.core.errors import ValidationError
from app.core.privacy import make_preview, sha256_hex
from app.ml_runtime import MlRuntime, get_ml_runtime
from app.scoring.engine import score_scan
from app.scoring.recommendations import default_recommendations

MAX_EXTRACTED_URLS = 10


@dataclass
class ScanDraft:
    """Hasil analisis siap-simpan (belum punya id/timestamp DB)."""

    type: str
    input_preview: str
    input_hash: str
    target_url: str | None
    verdict: str
    risk_score: int
    scores: dict
    indicators: list[Indicator] = field(default_factory=list)
    ml_info: dict = field(default_factory=dict)
    extracted_urls: list[dict] = field(default_factory=list)
    email_details: dict | None = None
    recommendations: list[str] = field(default_factory=list)
    llm_info: dict = field(default_factory=dict)
    duration_ms: int = 0


def _normalize_url(url: str) -> str:
    """Tambahkan skema default `http://` bila belum ada, untuk analisis."""
    u = (url or "").strip()
    if u and "://" not in u:
        u = "http://" + u
    return u


def _llm_placeholder(settings: Settings, enabled_request: bool) -> dict:
    """Info LLM. Gateway LLM (Fase 6/ML) belum aktif -> selalu nonaktif di sini."""
    provider = settings.llm_provider
    if provider == "none" or not enabled_request:
        return {"enabled": False, "provider": provider, "error": None}
    # Provider diminta tapi gateway belum tersedia -> nonaktif, scan tetap jalan.
    return {"enabled": False, "provider": provider, "error": "LLM gateway belum aktif"}


def _lexical_url_risk(url: str) -> tuple[int, str, list[Indicator]]:
    """Skor risiko URL berbasis rule lexical saja (tanpa jaringan)."""
    res = analyze_url_rules(url)
    outcome = score_scan(res.indicators)
    return outcome.risk_score, outcome.verdict, res.indicators


def _analyze_extracted_urls(
    urls: list[str], *, settings: Settings, db, ml: MlRuntime
) -> tuple[list[dict], list[Indicator], bool, float | None]:
    """Analisis URL hasil ekstraksi (lexical + ML opsional + intel untuk yang teratas).

    Mengembalikan `(out, top_indicators, intel_applied, top_ml)`:
    - `out`             : daftar {url, risk_score, verdict} untuk disimpan (extracted_urls).
    - `top_indicators`  : indikator URL paling berisiko (ikut menyumbang skor email/pesan).
    - `intel_applied`   : True bila indikator intel benar-benar ditambahkan (agar bobot intel
                          ikut dihitung di score_scan, bukan dianggap tidak tersedia).
    - `top_ml`          : probabilitas ML URL tertinggi (dipakai untuk rumus ml_score email).
    """
    out: list[dict] = []
    top_indicators: list[Indicator] = []
    top_risk = -1
    top_ml: float | None = None
    intel_applied = False

    for url in urls[:MAX_EXTRACTED_URLS]:
        risk, verdict, inds = _lexical_url_risk(url)
        ml_prob = ml.predict_url(url)  # None bila model ML belum tersedia
        if risk > top_risk:
            top_risk = risk
            top_indicators = inds
        if ml_prob is not None:
            top_ml = ml_prob if top_ml is None else max(top_ml, ml_prob)
        out.append({"url": url, "risk_score": risk, "verdict": verdict})

    # Intel (jaringan) hanya untuk URL teratas, sekali saja, bila URL aman (hindari SSRF).
    if out and settings.enable_active_checks:
        top_url = max(out, key=lambda x: x["risk_score"])["url"]
        if safe_net.check_url_safety(top_url):
            intel = intel_analyzer.analyze_intel(top_url, db=db, enable_active_checks=True)
            if intel.indicators:
                top_indicators = top_indicators + intel.indicators
                intel_applied = True
                res = score_scan(
                    top_indicators,
                    ml_probability=ml.predict_url(top_url),
                    intel_available=True,
                )
                for item in out:
                    if item["url"] == top_url:
                        item["risk_score"] = res.risk_score
                        item["verdict"] = res.verdict
    return out, top_indicators, intel_applied, top_ml


def scan_url(
    url: str,
    *,
    settings: Settings,
    db=None,
    ml: MlRuntime | None = None,
    whois_fn=None,
    tls_fn=None,
    use_llm: bool = True,
    resolver=None,
) -> ScanDraft:
    """Analisis satu URL (endpoint /analyze/url). Menolak URL tidak aman (SSRF)."""
    ml = ml or get_ml_runtime()
    started = time.perf_counter()
    norm = _normalize_url(url)
    if not norm:
        raise ValidationError("URL tidak boleh kosong.")

    # Anti-SSRF: tolak lebih awal -> jaminan tidak ada socket keluar.
    try:
        safe_net.validate_url(norm, resolver=resolver)
    except safe_net.UnsafeURLError as exc:
        raise ValidationError(f"URL tidak diizinkan untuk dianalisis: {exc}") from exc

    indicators: list[Indicator] = list(analyze_url_rules(norm).indicators)
    intel = intel_analyzer.analyze_intel(
        norm,
        db=db,
        enable_active_checks=settings.enable_active_checks,
        whois_fn=whois_fn,
        tls_fn=tls_fn,
    )
    indicators.extend(intel.indicators)

    ml_prob = ml.predict_url(norm)
    outcome = score_scan(
        indicators, ml_probability=ml_prob, intel_available=settings.enable_active_checks
    )
    recs = default_recommendations(outcome.verdict, "url")

    return ScanDraft(
        type="url",
        input_preview=make_preview(norm, mask=False),
        input_hash=sha256_hex(norm),
        target_url=norm,
        verdict=outcome.verdict,
        risk_score=outcome.risk_score,
        scores=outcome.scores,
        indicators=indicators,
        ml_info={
            "available": ml_prob is not None,
            "model_version": ml.url_version if ml_prob is not None else None,
            "probability": ml_prob,
        },
        recommendations=recs,
        llm_info=_llm_placeholder(settings, use_llm),
        duration_ms=int((time.perf_counter() - started) * 1000),
    )


def scan_message(
    text: str, *, settings: Settings, db=None, ml: MlRuntime | None = None, use_llm: bool = True
) -> ScanDraft:
    """Analisis pesan teks (endpoint /analyze/message)."""
    ml = ml or get_ml_runtime()
    started = time.perf_counter()

    msg_res = text_analyzer.analyze_message_rules(text)
    urls = text_analyzer.extract_urls_from_text(text, limit=MAX_EXTRACTED_URLS)
    extracted, top_inds, intel_applied, _top_ml = _analyze_extracted_urls(
        urls, settings=settings, db=db, ml=ml
    )

    indicators: list[Indicator] = list(msg_res.indicators) + top_inds
    ml_prob = ml.predict_text(text)
    outcome = score_scan(indicators, ml_probability=ml_prob, intel_available=intel_applied)
    recs = default_recommendations(outcome.verdict, "message")

    return ScanDraft(
        type="message",
        input_preview=make_preview(text, mask=True),
        input_hash=sha256_hex(text),
        target_url=None,
        verdict=outcome.verdict,
        risk_score=outcome.risk_score,
        scores=outcome.scores,
        indicators=indicators,
        ml_info={
            "available": ml_prob is not None,
            "model_version": ml.text_version if ml_prob is not None else None,
            "probability": ml_prob,
        },
        extracted_urls=extracted,
        recommendations=recs,
        llm_info=_llm_placeholder(settings, use_llm),
        duration_ms=int((time.perf_counter() - started) * 1000),
    )


def scan_email(
    raw: bytes, *, settings: Settings, db=None, ml: MlRuntime | None = None, use_llm: bool = True
) -> ScanDraft:
    """Analisis file `.eml` (endpoint /analyze/email)."""
    ml = ml or get_ml_runtime()
    started = time.perf_counter()

    parsed = email_analyzer.parse_eml(raw)
    eml_res = email_analyzer.analyze_email_rules(parsed)
    body_msg_res = text_analyzer.analyze_message_rules(parsed.body_text)

    # URL dari body teks + link href, unik, maks 10.
    urls: list[str] = []
    for link in parsed.links:
        href = link.get("href")
        if href and href.lower().startswith("http"):
            urls.append(href)
    urls += text_analyzer.extract_urls_from_text(parsed.body_text)
    urls = list(dict.fromkeys(urls))[:MAX_EXTRACTED_URLS]
    extracted, top_inds, intel_applied, url_ml = _analyze_extracted_urls(
        urls, settings=settings, db=db, ml=ml
    )

    indicators: list[Indicator] = list(eml_res.indicators) + list(body_msg_res.indicators)
    indicators += top_inds

    # Rumus 03_ARCHITECTURE §4: ml_score email = 0.6·teks + 0.4·(skor ML URL tertinggi).
    # Bila salah satu komponen tidak tersedia, ambil yang ada (hindari bobot semu).
    text_ml = ml.predict_text(parsed.body_text)
    if text_ml is not None and url_ml is not None:
        ml_prob = 0.6 * text_ml + 0.4 * url_ml
    else:
        ml_prob = text_ml if text_ml is not None else url_ml
    if ml_prob is None:
        ml_version = None
    elif text_ml is not None:
        ml_version = ml.text_version
    else:
        ml_version = ml.url_version
    outcome = score_scan(
        indicators,
        ml_probability=ml_prob,
        intel_available=intel_applied,
        email_auth_all_fail=email_analyzer.email_auth_all_fail(parsed),
    )
    recs = default_recommendations(outcome.verdict, "email")

    preview_src = parsed.subject or parsed.from_header or "email"
    return ScanDraft(
        type="email",
        input_preview=make_preview(preview_src, mask=True),
        input_hash=sha256_hex(parsed.body_text or preview_src),
        target_url=None,
        verdict=outcome.verdict,
        risk_score=outcome.risk_score,
        scores=outcome.scores,
        indicators=indicators,
        ml_info={
            "available": ml_prob is not None,
            "model_version": ml_version,
            "probability": ml_prob,
        },
        extracted_urls=extracted,
        email_details={
            "from_": parsed.from_header,
            "from_domain": parsed.from_domain,
            "reply_to_domain": parsed.reply_to_domain,
            "return_path_domain": parsed.return_path_domain,
            "subject": parsed.subject,
            "auth": parsed.auth,
            "received_hops": parsed.received_hops,
            "links": parsed.links,
            "attachments": parsed.attachments,
        },
        recommendations=recs,
        llm_info=_llm_placeholder(settings, use_llm),
        duration_ms=int((time.perf_counter() - started) * 1000),
    )


__all__ = [
    "ScanDraft",
    "scan_url",
    "scan_message",
    "scan_email",
    "MAX_EXTRACTED_URLS",
    "extract_url_features",
]
