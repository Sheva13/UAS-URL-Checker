"""Rule URL lexical (T2.2/T2.3) — TANPA jaringan.

Rule yang bergantung jaringan (umur domain, TLS) ada di :mod:`analyzers.intel`,
blocklist di :mod:`analyzers.blocklist`. ID & bobot persis katalog
`03_ARCHITECTURE.md §5`. Setiap rule punya test positif & negatif.
"""

from app.analyzers.base import AnalyzerResult, Indicator
from app.analyzers.features import extract_url_features


def _ind(code, severity, weight, title, description, evidence=None) -> Indicator:
    return Indicator(
        code=code,
        category="url",
        severity=severity,
        weight=weight,
        title=title,
        description=description,
        evidence=evidence,
    )


def analyze_url_rules(url: str) -> AnalyzerResult:
    """Terapkan semua rule URL_* berbasis fitur lexical."""
    f = extract_url_features(url)
    inds: list[Indicator] = []

    if f["is_ip_host"]:
        inds.append(
            _ind(
                "URL_IP_HOST",
                "high",
                25,
                "Host berupa alamat IP",
                "URL menggunakan alamat IP langsung, bukan nama domain.",
                f.get("registered_domain"),
            )
        )
    if f["has_userinfo"]:
        inds.append(
            _ind(
                "URL_AT_SYMBOL",
                "high",
                20,
                "Ada simbol '@' pada URL",
                "Simbol '@' dapat menyamarkan domain tujuan sebenarnya.",
            )
        )
    if f["has_punycode"]:
        inds.append(
            _ind(
                "URL_PUNYCODE",
                "high",
                20,
                "Domain punycode",
                "Host mengandung 'xn--' (karakter non-Latin/homograf).",
            )
        )
    if f["len_url"] > 75:
        inds.append(
            _ind(
                "URL_LONG",
                "low",
                8,
                "URL sangat panjang",
                f"Panjang URL {f['len_url']} karakter (> 75).",
            )
        )
    if f["n_subdomains"] > 3:
        inds.append(
            _ind(
                "URL_SUBDOMAIN_DEPTH",
                "medium",
                10,
                "Subdomain terlalu dalam",
                f"Jumlah level subdomain: {f['n_subdomains']}.",
            )
        )
    if f["tld_suspicious"]:
        inds.append(
            _ind(
                "URL_SUSPICIOUS_TLD",
                "medium",
                12,
                "TLD mencurigakan",
                "Domain memakai TLD yang sering dipakai phishing.",
            )
        )
    if not f["is_https"]:
        inds.append(
            _ind(
                "URL_NO_HTTPS",
                "low",
                8,
                "Tanpa HTTPS",
                "URL memakai skema http (tidak terenkripsi).",
            )
        )
    if f["min_levenshtein_to_brand"] <= 2 and not f["is_official_brand_domain"]:
        inds.append(
            _ind(
                "URL_TYPOSQUAT",
                "high",
                30,
                "Domain meniru brand terkenal",
                "Nama domain sangat mirip (jarak edit ≤ 2) dengan brand populer.",
                f.get("registered_domain"),
            )
        )
    if f["brand_in_subdomain_or_path"]:
        inds.append(
            _ind(
                "URL_BRAND_IN_SUBDOMAIN",
                "high",
                25,
                "Nama brand di subdomain/path",
                "Nama brand muncul di subdomain/path, tetapi domain terdaftar berbeda.",
            )
        )
    if f["is_shortener"]:
        inds.append(
            _ind(
                "URL_SHORTENER",
                "medium",
                10,
                "URL pemendek",
                "Domain adalah layanan pemendek URL (tujuan disembunyikan).",
            )
        )
    if f["n_sensitive_keywords"] > 0:
        inds.append(
            _ind(
                "URL_KEYWORDS",
                "low",
                8,
                "Kata kunci sensitif",
                "Host/path memuat kata pemicu (login, verifikasi, akun, dsb).",
            )
        )

    return AnalyzerResult(indicators=inds)
