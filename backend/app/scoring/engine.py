"""Mesin scoring (T1.3) — rumus persis `03_ARCHITECTURE.md §4`.

Ringkas:
    rule_score  = min(100, Σ weight indikator rule)
    intel_score = min(100, Σ weight indikator intel)
    ml_score    = 100 × probabilitas phishing (0..1)
    base        = Σ(w·skor) / Σ(w)  untuk komponen yang tersedia
                  (rule 0.45, ml 0.40, intel 0.15) -> dinormalisasi ulang
    final       = clamp(base + llm_adjust, 0, 100)
    override    : blocklist hit -> final=max(final,90)
                  email auth semua fail -> final=max(final,60)
                  tanpa indikator & ml<20 -> final=min(final,20)

Verdict: <30 safe, 30–69 suspicious, >=70 phishing.
"""

from dataclasses import dataclass, field

from app.analyzers.base import Indicator

# Indikator "rule" = berasal dari analyzer input; "intel" dihitung terpisah.
_RULE_CATEGORIES = {"url", "email", "message"}

RULE_WEIGHT = 0.45
ML_WEIGHT = 0.40
INTEL_WEIGHT = 0.15


@dataclass
class ScoreOutcome:
    """Hasil perhitungan skor."""

    risk_score: int
    verdict: str
    scores: dict = field(default_factory=dict)


def verdict_for(score: float) -> str:
    """Petakan skor 0–100 ke verdict (ambang 30/70)."""
    if score < 30:
        return "safe"
    if score < 70:
        return "suspicious"
    return "phishing"


def _weighted_base(rule_score: float, ml_score: float | None, intel_score: float | None) -> float:
    """Rata-rata berbobot yang dinormalisasi ulang atas komponen yang tersedia."""
    parts: list[tuple[float, float]] = [(RULE_WEIGHT, rule_score)]
    if ml_score is not None:
        parts.append((ML_WEIGHT, ml_score))
    if intel_score is not None:
        parts.append((INTEL_WEIGHT, intel_score))
    total_w = sum(w for w, _ in parts)
    if total_w <= 0:
        return 0.0
    return sum(w * s for w, s in parts) / total_w


def score_scan(
    indicators: list[Indicator],
    *,
    ml_probability: float | None = None,
    intel_available: bool = False,
    llm_adjust: float = 0.0,
    email_auth_all_fail: bool = False,
) -> ScoreOutcome:
    """Hitung skor akhir dari daftar indikator + probabilitas ML opsional.

    `intel_available` menandai apakah pemeriksaan intel benar-benar dijalankan
    (jika tidak, komponen intel dikeluarkan dari rata-rata, bukan dianggap 0).
    """
    rule_score = min(
        100.0, float(sum(i.weight for i in indicators if i.category in _RULE_CATEGORIES))
    )
    intel_inds = [i for i in indicators if i.category == "intel"]
    intel_score = min(100.0, float(sum(i.weight for i in intel_inds))) if intel_available else None

    ml_score = None
    if ml_probability is not None:
        # clamp probabilitas ke 0..1 agar input aneh tidak merusak skor
        ml_score = 100.0 * max(0.0, min(1.0, float(ml_probability)))

    # clamp llm_adjust ke [-10, 10] (pertahanan berlapis; gateway juga membatasi)
    llm_adjust = max(-10.0, min(10.0, float(llm_adjust)))

    base = _weighted_base(rule_score, ml_score, intel_score)
    final = max(0.0, min(100.0, base + llm_adjust))

    # --- override ---
    codes = {i.code for i in indicators}
    if "URL_BLOCKLIST_HIT" in codes:
        final = max(final, 90.0)
    if email_auth_all_fail:
        final = max(final, 60.0)
    if not indicators and (ml_score is None or ml_score < 20):
        final = min(final, 20.0)

    risk_score = int(round(max(0.0, min(100.0, final))))
    return ScoreOutcome(
        risk_score=risk_score,
        verdict=verdict_for(risk_score),
        scores={
            "rule": round(rule_score, 1),
            "ml": round(ml_score, 1) if ml_score is not None else None,
            "intel": round(intel_score, 1) if intel_score is not None else None,
            "llm_adjust": round(llm_adjust, 1),
        },
    )
