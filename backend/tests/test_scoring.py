"""Test T1.3: mesin scoring (rumus 03_ARCHITECTURE.md §4)."""

from app.analyzers.base import Indicator
from app.scoring.engine import score_scan, verdict_for


def _ind(code, category="url", weight=10, severity="medium"):
    return Indicator(
        code=code, category=category, severity=severity, weight=weight, title=code, description=code
    )


def test_verdict_thresholds():
    assert verdict_for(0) == "safe"
    assert verdict_for(29.9) == "safe"
    assert verdict_for(30) == "suspicious"
    assert verdict_for(69.9) == "suspicious"
    assert verdict_for(70) == "phishing"
    assert verdict_for(100) == "phishing"


def test_rule_only_weighted():
    # rule_score = 30, tanpa ml/intel -> base = 30
    out = score_scan([_ind("A", weight=30)])
    assert out.risk_score == 30
    assert out.verdict == "suspicious"
    assert out.scores["rule"] == 30.0
    assert out.scores["ml"] is None
    assert out.scores["intel"] is None


def test_normalisasi_saat_ml_dan_intel_tidak_ada():
    # Hanya rule -> base = rule_score (bobot dinormalisasi ke 1.0)
    out = score_scan([_ind("A", weight=40)])
    assert out.scores["rule"] == 40.0
    assert out.risk_score == 40


def test_semua_komponen_berbobot():
    # rule=100, ml=1.0(100), intel=50
    inds = [_ind("A", weight=100, category="url"), _ind("B", weight=50, category="intel")]
    out = score_scan(inds, ml_probability=1.0, intel_available=True)
    # base = 0.45*100 + 0.40*100 + 0.15*50 = 45+40+7.5 = 92.5
    assert out.risk_score == 92
    assert out.verdict == "phishing"
    assert out.scores["ml"] == 100.0
    assert out.scores["intel"] == 50.0


def test_override_blocklist_min_90():
    inds = [_ind("URL_BLOCKLIST_HIT", category="intel", weight=0, severity="critical")]
    out = score_scan(inds, intel_available=True)
    assert out.risk_score >= 90
    assert out.verdict == "phishing"


def test_override_email_auth_all_fail_min_60():
    out = score_scan([_ind("X", weight=5)], email_auth_all_fail=True)
    assert out.risk_score >= 60


def test_cap_20_saat_tanpa_indikator_dan_ml_rendah():
    out = score_scan([], ml_probability=0.05, intel_available=True)
    assert out.risk_score <= 20


def test_llm_adjust_clamped():
    out = score_scan([_ind("A", weight=50)], llm_adjust=999)
    assert out.scores["llm_adjust"] == 10.0
    out2 = score_scan([_ind("A", weight=50)], llm_adjust=-999)
    assert out2.scores["llm_adjust"] == -10.0


def test_skor_tidak_pernah_di_luar_0_100():
    out = score_scan([_ind("A", weight=300)])
    assert 0 <= out.risk_score <= 100
