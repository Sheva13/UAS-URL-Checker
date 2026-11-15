"""core/safe_net.py — satu-satunya pintu jaringan keluar + anti-SSRF (T2.1).

Aturan (08_SECURITY_ETHICS.md §2):
- hanya skema http/https; port ∈ {80,443}
- resolve DNS sekali, lalu blokir IP loopback/privat/link-local/reserved/CGNAT/metadata
- koneksi memakai IP hasil resolve (cegah DNS rebinding)
- timeout total ≤ 4 detik; tanpa follow redirect

Semua fungsi di sini TIDAK memakai library HTTP pihak ketiga. Hanya `socket`
dan `ssl` standar. Fungsi jaringan mudah di-mock pada test lewat parameter
`resolver`/`timeout`.
"""

import ipaddress
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit

ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {80, 443}
DEFAULT_TIMEOUT = 4.0

# Jaringan privat/khusus yang harus selalu ditolak (selain cek properti ipaddress).
_EXTRA_BLOCKED_NETS = [
    ipaddress.ip_network("100.64.0.0/10"),  # CGNAT
    ipaddress.ip_network("169.254.169.254/32"),  # metadata cloud (AWS/GCP)
    ipaddress.ip_network("fd00:ec2::254/128"),  # metadata IPv6 (AWS)
]


class UnsafeURLError(ValueError):
    """Dilempar saat URL/host ditolak oleh kebijakan keamanan jaringan."""


@dataclass
class ResolvedTarget:
    """Host yang sudah divalidasi + daftar IP publik hasil resolve."""

    host: str
    ips: list[str]
    port: int
    scheme: str


def is_blocked_ip(ip_str: str) -> bool:
    """True bila IP termasuk rentang yang dilarang untuk koneksi keluar."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True  # bukan IP valid -> anggap tidak aman
    if (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return True
    return any(ip in net for net in _EXTRA_BLOCKED_NETS)


def resolve_host(host: str, *, resolver=None) -> list[str]:
    """Resolve host -> daftar IP unik. IP literal dikembalikan apa adanya."""
    host = host.strip().strip("[]")
    # Jika host sudah berupa IP literal, jangan lakukan DNS.
    try:
        ipaddress.ip_address(host)
        return [host]
    except ValueError:
        pass

    if resolver is not None:
        return list(resolver(host))

    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise UnsafeURLError(f"Gagal resolve host: {host}") from exc
    ips: list[str] = []
    for info in infos:
        ip = info[4][0]
        if ip not in ips:
            ips.append(ip)
    return ips


def validate_url(url: str, *, resolver=None) -> ResolvedTarget:
    """Validasi skema/port/host dan pastikan semua IP publik. Raise UnsafeURLError."""
    try:
        parts = urlsplit(url)
    except ValueError as exc:  # mis. "http://[::1"
        raise UnsafeURLError("URL tidak dapat diurai") from exc

    scheme = (parts.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError(f"Skema tidak diizinkan: {scheme or '(kosong)'}")

    host = parts.hostname
    if not host:
        raise UnsafeURLError("Host kosong")
    # hostname sudah lowercase tanpa kurung siku untuk IPv6

    try:
        port = parts.port
    except ValueError as exc:  # mis. port 99999
        raise UnsafeURLError("Port tidak valid") from exc
    if port is None:
        port = 443 if scheme == "https" else 80
    if port not in ALLOWED_PORTS:
        raise UnsafeURLError(f"Port tidak diizinkan: {port}")

    ips = resolve_host(host, resolver=resolver)
    if not ips:
        raise UnsafeURLError("Host tidak memiliki alamat IP")

    for ip in ips:
        if is_blocked_ip(ip):
            raise UnsafeURLError("Host mengarah ke alamat privat/terlarang")

    return ResolvedTarget(host=host, ips=ips, port=port, scheme=scheme)


def check_url_safety(url: str, *, resolver=None) -> bool:
    """Helper: True bila URL lolos kebijakan (tanpa melakukan koneksi)."""
    try:
        validate_url(url, resolver=resolver)
        return True
    except UnsafeURLError:
        return False


def fetch_tls_info(url: str, *, timeout: float = DEFAULT_TIMEOUT, resolver=None) -> dict | None:
    """Cek sertifikat TLS ke host (SSRF-aman). Kembalikan dict info atau None bila gagal.

    Dict hasil: {"valid": bool, "not_after": str|None, "error": str|None}.
    Koneksi selalu ditutup (context manager) -> tidak ada resource leak.
    """
    try:
        target = validate_url(url, resolver=resolver)
    except UnsafeURLError as exc:
        return {"valid": False, "not_after": None, "error": str(exc)}

    ip = target.ips[0]
    context = ssl.create_default_context()  # verifikasi chain + hostname
    try:
        with socket.create_connection((ip, target.port), timeout=timeout) as raw:
            with context.wrap_socket(raw, server_hostname=target.host) as tls:
                cert = tls.getpeercert() or {}
                return {"valid": True, "not_after": cert.get("notAfter"), "error": None}
    except ssl.SSLError as exc:
        return {"valid": False, "not_after": None, "error": f"TLS: {exc}"}
    except (TimeoutError, OSError) as exc:
        return {"valid": False, "not_after": None, "error": f"Koneksi: {exc}"}
