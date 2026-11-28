"""core/safe_net.py — satu-satunya pintu jaringan keluar + anti-SSRF (T2.1).

Aturan (08_SECURITY_ETHICS.md §2):
- hanya skema http/https; port ∈ {80,443}
- resolve DNS sekali, lalu blokir IP loopback/privat/link-local/reserved/CGNAT/metadata
- koneksi memakai IP hasil resolve (cegah DNS rebinding)
- timeout total ≤ 4 detik; tanpa follow redirect otomatis

`fetch_json` adalah pengecualian terkontrol: ia boleh mengikuti redirect, tetapi
setiap hop divalidasi ulang lewat `validate_url` dan hanya HTTPS yang diterima.
Semua fungsi di sini TIDAK memakai library HTTP pihak ketiga. Hanya `socket`,
`ssl`, dan `http.client` standar. Fungsi jaringan mudah di-mock pada test lewat
parameter `resolver`/`timeout`.
"""

import http.client
import ipaddress
import json
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {80, 443}
DEFAULT_TIMEOUT = 4.0
MAX_REDIRECTS = 3
MAX_RESPONSE_BYTES = 512 * 1024
_REDIRECT_STATUSES = {301, 302, 303, 307, 308}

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


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection yang menyambung ke IP hasil validasi, bukan resolve ulang.

    Ini menutup celah DNS rebinding: nama host sudah diperiksa, lalu koneksi
    diarahkan ke IP yang sama persis. SNI dan verifikasi sertifikat tetap
    memakai nama host asli.
    """

    def __init__(self, host: str, ip: str, port: int, *, timeout: float):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._pinned_ip = ip

    def connect(self) -> None:
        self.sock = socket.create_connection((self._pinned_ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


def _request_path(url: str) -> str:
    parts = urlsplit(url)
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return path


def _https_get(
    target: ResolvedTarget,
    url: str,
    *,
    timeout: float,
    max_bytes: int,
) -> tuple[int, dict[str, str], bytes] | None:
    """GET satu URL lewat koneksi HTTPS yang sudah di-pin ke IP target."""
    conn = _PinnedHTTPSConnection(target.host, target.ips[0], target.port, timeout=timeout)
    try:
        conn.request(
            "GET",
            _request_path(url),
            headers={
                "Accept": "application/rdap+json, application/json",
                "User-Agent": "PhishLens/1.0",
            },
        )
        response = conn.getresponse()
        body = response.read(max_bytes + 1)
        headers = {key.lower(): value for key, value in response.getheaders()}
        if len(body) > max_bytes:
            return None
        return response.status, headers, body
    finally:
        conn.close()


def fetch_json(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    resolver=None,
    max_redirects: int = MAX_REDIRECTS,
    max_bytes: int = MAX_RESPONSE_BYTES,
) -> dict | None:
    """GET JSON lewat HTTPS yang aman dari SSRF. ``None`` bila gagal.

    Redirect diikuti maksimal ``max_redirects``. Setiap hop divalidasi ulang
    (skema, port, IP publik) dan hanya HTTPS yang diizinkan, sehingga server
    RDAP tidak bisa mengalihkan permintaan ke jaringan internal. Body dibatasi
    ``max_bytes`` agar respons raksasa tidak menghabiskan memori.
    """
    if max_redirects < 0 or max_bytes <= 0:
        return None
    deadline = time.monotonic() + timeout
    current = url
    for _ in range(max_redirects + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        try:
            target = validate_url(current, resolver=resolver)
        except UnsafeURLError:
            return None
        if target.scheme != "https":
            return None
        try:
            response = _https_get(target, current, timeout=remaining, max_bytes=max_bytes)
        except (OSError, http.client.HTTPException):
            return None
        if response is None:
            return None
        status, headers, body = response
        if status in _REDIRECT_STATUSES:
            location = headers.get("location")
            if not location:
                return None
            current = urljoin(current, location)
            continue
        if status != 200:
            return None
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) else None
    return None
