"""Test T2.1: safe_net (anti-SSRF). Tidak menyentuh internet (resolver di-mock)."""

import pytest

from app.core.safe_net import (
    UnsafeURLError,
    check_url_safety,
    fetch_tls_info,
    is_blocked_ip,
    validate_url,
)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",
        "::1",
        "fe80::1",
        "224.0.0.1",
    ],
)
def test_ip_terlarang(ip):
    assert is_blocked_ip(ip) is True


@pytest.mark.parametrize("ip", ["8.8.8.8", "93.184.216.34", "1.1.1.1"])
def test_ip_publik_diizinkan(ip):
    assert is_blocked_ip(ip) is False


def test_tolak_loopback_dan_metadata():
    with pytest.raises(UnsafeURLError):
        validate_url("http://127.0.0.1:5432/")
    with pytest.raises(UnsafeURLError):
        validate_url("http://169.254.169.254/latest/meta-data/")


def test_tolak_localhost():
    # resolver mengembalikan loopback -> ditolak
    with pytest.raises(UnsafeURLError):
        validate_url("http://localhost/", resolver=lambda h: ["127.0.0.1"])


def test_tolak_dns_rebinding_privat():
    with pytest.raises(UnsafeURLError):
        validate_url("http://evil.example/", resolver=lambda h: ["10.0.0.5"])


def test_tolak_skema_dan_port():
    with pytest.raises(UnsafeURLError):
        validate_url("ftp://example.com/")
    with pytest.raises(UnsafeURLError):
        validate_url("http://example.com:8080/")
    with pytest.raises(UnsafeURLError):
        validate_url("http://example.com:99999/")


def test_tolak_url_rusak():
    with pytest.raises(UnsafeURLError):
        validate_url("http://[::1")


def test_terima_host_publik_dengan_resolver_mock():
    target = validate_url("https://www.contoh.example/", resolver=lambda h: ["93.184.216.34"])
    assert target.port == 443
    assert target.ips == ["93.184.216.34"]


def test_check_url_safety_boolean():
    assert check_url_safety("http://127.0.0.1/") is False
    assert check_url_safety("https://ok.example/", resolver=lambda h: ["8.8.8.8"]) is True


def test_fetch_tls_info_url_terlarang_tanpa_koneksi():
    # URL diblokir -> dict valid False, TANPA membuka socket
    info = fetch_tls_info("http://169.254.169.254/")
    assert info is not None
    assert info["valid"] is False
    assert info["error"]
