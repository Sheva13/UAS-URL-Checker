"""Ekstraksi fitur lexical dari string URL (T2.2).

Fungsi tunggal :func:`extract_url_features` dipakai oleh analyzer URL **dan**
(kelak) pelatihan model ML, agar konsisten (fitur sama untuk train & inferensi).
TIDAK memakai jaringan sama sekali. Aman terhadap input aneh (string kosong,
URL tanpa skema, IPv6, dsb).
"""

import ipaddress
import json
import math
import re
from pathlib import Path
from urllib.parse import urlsplit

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load_json(name: str):
    with open(_DATA_DIR / name, encoding="utf-8") as fh:
        return json.load(fh)


_BRANDS: dict[str, list[str]] = _load_json("brands.json")
_SUSPICIOUS_TLDS: set[str] = {t.lstrip(".") for t in _load_json("suspicious_tlds.json")}
_SHORTENERS: set[str] = set(_load_json("shorteners.json"))
_URL_KEYWORDS: list[str] = _load_json("keywords_id_en.json")["url_keywords"]
# Nama resmi (domain) semua brand, untuk cek "brand di subdomain/path".
_OFFICIAL_DOMAINS: set[str] = {d for domains in _BRANDS.values() for d in domains}

_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://")


def _split(url: str):
    """urlsplit yang tahan input aneh; tambahkan skema default bila tak ada."""
    text = (url or "").strip()
    if not _SCHEME_RE.match(text):
        text = "http://" + text
    try:
        return urlsplit(text)
    except ValueError:
        return urlsplit("http://invalid.invalid")


def _entropy(text: str) -> float:
    """Entropi Shannon (bit) dari sebuah string; 0.0 untuk string kosong."""
    if not text:
        return 0.0
    counts: dict[str, int] = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(text)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def _levenshtein(a: str, b: str) -> int:
    """Jarak edit Levenshtein (DP iteratif, hemat memori)."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost))
        prev = cur
    return prev[-1]


def registered_domain(host: str) -> str:
    """Perkiraan domain terdaftar = dua label terakhir (heuristik, bukan PSL penuh)."""
    labels = [p for p in (host or "").split(".") if p]
    if len(labels) <= 2:
        return ".".join(labels)
    return ".".join(labels[-2:])


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def is_shortener_url(url: str) -> bool:
    """True bila host URL adalah layanan pemendek yang dikenal."""
    host = (_split(url).hostname or "").lower()
    return host in _SHORTENERS


def extract_url_features(url: str) -> dict:
    """Hitung kamus fitur lexical dari `url`. Selalu mengembalikan semua key."""
    parts = _split(url)
    host = (parts.hostname or "").lower()
    path = parts.path or ""
    query = parts.query or ""
    scheme = (parts.scheme or "").lower()
    full = url or ""

    try:
        port = parts.port
    except ValueError:
        port = -1
    has_port = port is not None and port not in (None, -1, 80, 443)

    host_labels = [p for p in host.split(".") if p]
    tld = host_labels[-1] if host_labels else ""
    reg_domain = registered_domain(host)
    host_no_reg = host[: -len(reg_domain)] if reg_domain and host.endswith(reg_domain) else host
    host_and_path = f"{host}{path}".lower()

    n_digits = sum(ch.isdigit() for ch in full)
    n_sensitive_keywords = sum(host_and_path.count(kw.lower()) for kw in _URL_KEYWORDS)

    # brand muncul di subdomain/path tetapi domain terdaftar bukan milik brand itu
    brand_in_subdomain_or_path = False
    for brand in _BRANDS:
        if brand in host_no_reg.lower() or brand in path.lower():
            if reg_domain not in _OFFICIAL_DOMAINS:
                brand_in_subdomain_or_path = True
                break

    # jarak edit minimum dari tiap brand ke label domain terdaftar (deteksi typosquat)
    min_lev = 999
    domain_labels = [lbl for lbl in reg_domain.split(".") if lbl]
    for brand in _BRANDS:
        for label in domain_labels:
            min_lev = min(min_lev, _levenshtein(brand, label))

    return {
        "len_url": len(full),
        "len_host": len(host),
        "len_path": len(path),
        "len_query": len(query),
        "n_dots": full.count("."),
        "n_hyphens": full.count("-"),
        "n_underscores": full.count("_"),
        "n_digits": n_digits,
        "n_special": sum(full.count(c) for c in "=$%@&;!"),
        "digit_ratio": round(n_digits / max(1, len(full)), 4),
        "n_at": full.count("@"),
        "n_percent": full.count("%"),
        "n_slash": full.count("/"),
        "is_ip_host": _is_ip(host),
        "n_subdomains": max(0, len(host_labels) - 2),
        "has_punycode": "xn--" in host,
        "tld_suspicious": tld in _SUSPICIOUS_TLDS,
        "host_entropy": round(_entropy(host), 4),
        "has_port": has_port,
        "is_https": scheme == "https",
        "has_userinfo": parts.username is not None,
        "n_sensitive_keywords": n_sensitive_keywords,
        "brand_in_subdomain_or_path": brand_in_subdomain_or_path,
        "min_levenshtein_to_brand": min_lev,
        "is_shortener": host in _SHORTENERS,
        "path_depth": len([seg for seg in path.split("/") if seg]),
        "n_params": len([p for p in query.split("&") if p]) if query else 0,
        "registered_domain": reg_domain,
        "is_official_brand_domain": reg_domain in _OFFICIAL_DOMAINS,
    }


# Urutan fitur numerik untuk model ML. Ini adalah kontrak train/inferensi:
# mengubah isi atau urutan berarti model harus dilatih ulang. ``registered_domain``
# sengaja tidak dipakai karena berupa string (bukan fitur numerik).
FEATURE_NAMES: tuple[str, ...] = (
    "len_url",
    "len_host",
    "len_path",
    "len_query",
    "n_dots",
    "n_hyphens",
    "n_underscores",
    "n_digits",
    "n_special",
    "digit_ratio",
    "n_at",
    "n_percent",
    "n_slash",
    "is_ip_host",
    "n_subdomains",
    "has_punycode",
    "tld_suspicious",
    "host_entropy",
    "has_port",
    "is_https",
    "has_userinfo",
    "n_sensitive_keywords",
    "brand_in_subdomain_or_path",
    "min_levenshtein_to_brand",
    "is_shortener",
    "path_depth",
    "n_params",
    "is_official_brand_domain",
)


def url_feature_vector(url: str) -> list[float]:
    """Vektor fitur numerik dengan urutan tetap untuk training dan inferensi.

    Selalu memakai :func:`extract_url_features` sebagai satu-satunya sumber
    perhitungan, sehingga tidak ada dua versi logika fitur.
    """
    feats = extract_url_features(url)
    return [float(feats[name]) for name in FEATURE_NAMES]
