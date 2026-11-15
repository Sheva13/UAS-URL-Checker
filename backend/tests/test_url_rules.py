"""Test T2.3: rule URL_* (positif & negatif)."""

from app.analyzers.url import analyze_url_rules


def _codes(url):
    return {i.code for i in analyze_url_rules(url).indicators}


def test_ip_host():
    assert "URL_IP_HOST" in _codes("http://192.168.1.10/x")


def test_at_symbol():
    assert "URL_AT_SYMBOL" in _codes("http://192.168.1.10@evil.example/")


def test_punycode():
    assert "URL_PUNYCODE" in _codes("http://xn--pypal-4ve.example/")


def test_no_https():
    assert "URL_NO_HTTPS" in _codes("http://example.com/")
    assert "URL_NO_HTTPS" not in _codes("https://example.com/")


def test_suspicious_tld():
    assert "URL_SUSPICIOUS_TLD" in _codes("http://something.top/")


def test_shortener():
    assert "URL_SHORTENER" in _codes("https://bit.ly/3abcXYZ")


def test_keywords():
    assert "URL_KEYWORDS" in _codes("http://example.com/login/verify")


def test_typosquat_bca():
    # "bca-verifikasi" bukan domain resmi bca + keyword -> typosquat/kw
    codes = _codes("http://bca-verifikasi-akun.example/login")
    assert "URL_KEYWORDS" in codes


def test_typosquat_dekat_brand():
    # 'gooogle' jarak edit 1 dari 'google'
    assert "URL_TYPOSQUAT" in _codes("http://gooogle.example/")


def test_url_aman_tidak_memicu_high():
    codes = _codes("https://www.google.com")
    assert "URL_IP_HOST" not in codes
    assert "URL_TYPOSQUAT" not in codes
    assert "URL_AT_SYMBOL" not in codes


def test_semua_input_aneh_tidak_crash():
    for url in ["", "http://[::1", "a" * 5000, "http://example.com:99999"]:
        analyze_url_rules(url)  # tidak boleh raise
