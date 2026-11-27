"""Test T2.2: fitur lexical URL (termasuk input aneh tidak boleh crash)."""

import pytest

from app.analyzers.features import (
    FEATURE_NAMES,
    extract_url_features,
    registered_domain,
    url_feature_vector,
)


def test_fitur_dasar():
    f = extract_url_features("https://www.google.com/search?q=abc")
    assert f["is_https"] is True
    assert f["is_ip_host"] is False
    assert f["n_subdomains"] >= 1
    assert f["n_params"] == 1
    assert "registered_domain" in f


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "http://[::1",
        "a" * 5000,
        "http://",
        "javascript:alert(1)",
        "http://exa mple.com",
        "http://example.com:99999",
        "http://xn--.com",
    ],
)
def test_input_aneh_tidak_crash(url):
    f = extract_url_features(url)
    # semua key harus ada, tipe dasar benar
    assert isinstance(f["len_url"], int)
    assert isinstance(f["digit_ratio"], float)
    assert isinstance(f["tld_suspicious"], bool)


def test_digit_ratio_tidak_bagi_nol():
    # string kosong -> digit_ratio 0.0 (bukan ZeroDivisionError)
    assert extract_url_features("")["digit_ratio"] == 0.0


def test_ip_host_terdeteksi():
    assert extract_url_features("http://192.168.1.10/x")["is_ip_host"] is True
    assert extract_url_features("http://[::1]/")["is_ip_host"] is True


def test_punycode_terdeteksi():
    assert extract_url_features("http://xn--pypal-4ve.example/")["has_punycode"] is True


def test_registered_domain():
    assert registered_domain("a.b.example.co.id") == "co.id"  # heuristik 2 label
    assert registered_domain("example.com") == "example.com"


def test_official_brand_domain():
    assert extract_url_features("https://www.google.com")["is_official_brand_domain"] is True
    assert extract_url_features("http://google-login.example")["is_official_brand_domain"] is False


def test_feature_vector_kontrak_numerik():
    """Vektor ML = semua fitur numerik, tanpa `registered_domain` (string)."""
    feats = extract_url_features("https://www.google.com/search?q=abc")
    assert set(FEATURE_NAMES) == set(feats) - {"registered_domain"}
    assert len(FEATURE_NAMES) == len(set(FEATURE_NAMES))

    vector = url_feature_vector("https://www.google.com/search?q=abc")
    assert len(vector) == len(FEATURE_NAMES)
    assert all(isinstance(value, float) for value in vector)
    # Urutan dibekukan: elemen pertama selalu len_url.
    assert vector[0] == float(feats["len_url"])


@pytest.mark.parametrize("url", ["", "http://[::1", "a" * 5000, "javascript:alert(1)"])
def test_feature_vector_input_aneh_tidak_crash(url):
    vector = url_feature_vector(url)
    assert len(vector) == len(FEATURE_NAMES)
    assert all(isinstance(value, float) for value in vector)
