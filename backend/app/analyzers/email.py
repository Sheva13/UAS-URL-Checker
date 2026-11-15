"""Parser & analyzer email `.eml` (T4.3/T4.4).

Membaca header penting, Authentication-Results (SPF/DKIM/DMARC), link body
(termasuk deteksi mismatch teks vs href), dan metadata lampiran (nama,
ekstensi, ukuran, SHA-256) — **isi lampiran tidak pernah disimpan/dibuka**.

Aman terhadap `.eml` aneh: header hilang, charset rusak, MIME rusak -> tidak
crash (parser hanya menangkap data yang bisa dibaca). Semua stdlib `email`.
"""

import hashlib
import re
from dataclasses import dataclass, field
from email import policy
from email.message import Message
from email.parser import BytesParser

from app.analyzers.base import AnalyzerResult, Indicator
from app.analyzers.features import registered_domain

_DANGEROUS_EXT = {
    ".exe",
    ".scr",
    ".js",
    ".vbs",
    ".bat",
    ".apk",
    ".iso",
    ".html",
    ".htm",
    ".lnk",
    ".docm",
    ".xlsm",
    ".jar",
    ".com",
    ".pif",
}
_AUTH_RE = re.compile(r"(spf|dkim|dmarc)\s*=\s*([a-zA-Z]+)", re.IGNORECASE)
_HREF_RE = re.compile(
    r"""<a\s+[^>]*href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", re.IGNORECASE | re.DOTALL
)
_DOMAIN_IN_TEXT_RE = re.compile(r"([a-z0-9][a-z0-9.\-]+\.[a-z]{2,})", re.IGNORECASE)


@dataclass
class EmailParseResult:
    """Data terstruktur hasil parsing email."""

    from_header: str | None = None
    from_domain: str | None = None
    reply_to_domain: str | None = None
    return_path_domain: str | None = None
    subject: str | None = None
    auth: dict = field(default_factory=lambda: {"spf": "none", "dkim": "none", "dmarc": "none"})
    received_hops: int = 0
    links: list[dict] = field(default_factory=list)
    attachments: list[dict] = field(default_factory=list)
    body_text: str = ""
    has_auth_results: bool = False


def _domain_of(addr: str | None) -> str | None:
    if not addr:
        return None
    addr = addr.strip()
    m = re.search(r"@([\w.\-]+)", addr)
    if m:
        return m.group(1).lower().strip(".")
    return None


def _display_name(from_header: str | None) -> str:
    if not from_header:
        return ""
    m = re.match(r'^\s*"?([^"<]*)"?\s*<', from_header)
    return (m.group(1).strip() if m else "").lower()


def parse_eml(raw: bytes) -> EmailParseResult:
    """Parse bytes `.eml` menjadi EmailParseResult. Tidak melempar untuk input aneh."""
    result = EmailParseResult()
    try:
        msg: Message = BytesParser(policy=policy.default).parsebytes(raw)
    except Exception:
        return result

    result.from_header = msg.get("From")
    result.from_domain = _domain_of(result.from_header)
    result.reply_to_domain = _domain_of(msg.get("Reply-To"))
    result.return_path_domain = _domain_of(msg.get("Return-Path"))
    result.subject = msg.get("Subject")

    received = msg.get_all("Received") or []
    result.received_hops = len(received)

    auth_header = msg.get("Authentication-Results")
    if auth_header:
        result.has_auth_results = True
        for key, val in _AUTH_RE.findall(str(auth_header)):
            result.auth[key.lower()] = val.lower()

    # Body + link + lampiran.
    body_chunks: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = (part.get("Content-Disposition") or "").lower()
            if part.get_filename() or "attachment" in disp:
                try:
                    payload = part.get_payload(decode=True) or b""
                except Exception:
                    payload = b""
                filename = part.get_filename() or "attachment"
                ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
                result.attachments.append(
                    {
                        "filename": filename,
                        "extension": ext,
                        "size": len(payload),
                        "sha256": hashlib.sha256(payload).hexdigest(),
                    }
                )
                continue
            if ctype in ("text/plain", "text/html"):
                try:
                    body_chunks.append(part.get_content())
                except Exception:
                    pass
    else:
        try:
            body_chunks.append(msg.get_content())
        except Exception:
            pass

    result.body_text = "\n".join(body_chunks)
    result.links = _extract_links(result.body_text)
    return result


def _extract_links(body: str) -> list[dict]:
    """Ekstrak pasangan (teks, href) dari HTML; deteksi mismatch domain."""
    links: list[dict] = []
    for href, inner in _HREF_RE.findall(body or ""):
        text_domain = None
        m = _DOMAIN_IN_TEXT_RE.search(inner or "")
        if m:
            text_domain = m.group(1).lower()
        href_domain = None
        m2 = re.search(r"https?://([^/]+)", href or "", re.IGNORECASE)
        if m2:
            href_domain = m2.group(1).lower()
        mismatch = bool(
            text_domain
            and href_domain
            and registered_domain(text_domain) != registered_domain(href_domain)
        )
        links.append(
            {"text": inner.strip()[:120] if inner else None, "href": href, "mismatch": mismatch}
        )
    return links[:20]


def _ind(code, severity, weight, title, description) -> Indicator:
    return Indicator(
        code=code,
        category="email",
        severity=severity,
        weight=weight,
        title=title,
        description=description,
    )


def analyze_email_rules(parsed: EmailParseResult) -> AnalyzerResult:
    """Terapkan rule EML_* sesuai katalog."""
    inds: list[Indicator] = []
    auth = parsed.auth

    if auth["spf"] in ("fail", "softfail"):
        inds.append(_ind("EML_SPF_FAIL", "medium", 15, "SPF gagal", f"Hasil SPF: {auth['spf']}."))
    if auth["dkim"] == "fail":
        inds.append(_ind("EML_DKIM_FAIL", "medium", 15, "DKIM gagal", "Hasil DKIM: fail."))
    if auth["dmarc"] == "fail":
        inds.append(_ind("EML_DMARC_FAIL", "high", 20, "DMARC gagal", "Hasil DMARC: fail."))

    if (
        parsed.from_domain
        and parsed.reply_to_domain
        and parsed.from_domain != parsed.reply_to_domain
    ):
        inds.append(
            _ind(
                "EML_FROM_REPLYTO_MISMATCH",
                "medium",
                15,
                "Domain From ≠ Reply-To",
                f"From {parsed.from_domain} vs Reply-To {parsed.reply_to_domain}.",
            )
        )
    if (
        parsed.from_domain
        and parsed.return_path_domain
        and parsed.from_domain != parsed.return_path_domain
    ):
        inds.append(
            _ind(
                "EML_FROM_RETURNPATH_MISMATCH",
                "medium",
                10,
                "Domain From ≠ Return-Path",
                f"From {parsed.from_domain} vs Return-Path {parsed.return_path_domain}.",
            )
        )

    # Display name memuat brand tetapi domain pengirim beda.
    from app.analyzers.features import _BRANDS, _OFFICIAL_DOMAINS

    disp = _display_name(parsed.from_header)
    if disp and parsed.from_domain and parsed.from_domain not in _OFFICIAL_DOMAINS:
        if any(brand in disp for brand in _BRANDS):
            inds.append(
                _ind(
                    "EML_DISPLAY_NAME_SPOOF",
                    "high",
                    25,
                    "Display name memakai nama brand",
                    "Nama tampilan menyerupai brand, domain pengirim berbeda.",
                )
            )

    if any(link.get("mismatch") for link in parsed.links):
        inds.append(
            _ind(
                "EML_LINK_MISMATCH",
                "high",
                25,
                "Teks link ≠ tujuan",
                "Teks link menampilkan domain berbeda dari href sebenarnya.",
            )
        )

    dangerous = [a for a in parsed.attachments if a["extension"] in _DANGEROUS_EXT]
    if dangerous:
        inds.append(
            _ind(
                "EML_DANGEROUS_ATTACHMENT",
                "high",
                25,
                "Lampiran berbahaya",
                "Ekstensi lampiran berisiko: "
                + ", ".join(sorted({a["extension"] for a in dangerous})),
            )
        )
    for a in parsed.attachments:
        parts = a["filename"].split(".")
        if len(parts) >= 3 and ("." + parts[-1].lower()) in _DANGEROUS_EXT:
            inds.append(
                _ind(
                    "EML_DOUBLE_EXTENSION",
                    "high",
                    25,
                    "Ekstensi ganda",
                    f"Nama lampiran berekstensi ganda: {a['filename']}",
                )
            )
            break

    if not parsed.has_auth_results:
        inds.append(
            _ind(
                "EML_NO_AUTH_RESULTS",
                "info",
                3,
                "Tanpa Authentication-Results",
                "Email tidak memuat header Authentication-Results.",
            )
        )

    return AnalyzerResult(indicators=inds)


def email_auth_all_fail(parsed: EmailParseResult) -> bool:
    """True bila SPF, DKIM, dan DMARC semuanya fail (memicu override skor)."""
    a = parsed.auth
    return a["spf"] in ("fail", "softfail") and a["dkim"] == "fail" and a["dmarc"] == "fail"
