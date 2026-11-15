"""Privasi & preview (T1.4): masking PII ringan + hash + preview 200 karakter.

Aturan (08_SECURITY_ETHICS.md §4): yang disimpan hanya preview ≤ 200 karakter
(termasking), hash, dan hasil analisis. Untuk scan URL, URL itu sendiri adalah
objek analisis sehingga disimpan utuh di kolom `target_url` (lihat ERD).
"""

import hashlib
import re

# Regex sederhana & tidak catastrophic (tanpa backtracking berlebih).
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.\-]+")
_PHONE_RE = re.compile(r"(?:\+62|62|0)8\d{7,12}")
_NUM16_RE = re.compile(r"\b\d{12,19}\b")

PREVIEW_MAX = 200


def mask_pii(text: str) -> str:
    """Ganti email/telepon/deret angka panjang dengan penanda."""
    if not text:
        return ""
    text = _EMAIL_RE.sub("[EMAIL]", text)
    text = _PHONE_RE.sub("[PHONE]", text)
    text = _NUM16_RE.sub("[NUMBER]", text)
    return text


def make_preview(text: str, *, mask: bool = True, max_len: int = PREVIEW_MAX) -> str:
    """Bangun preview ≤ max_len karakter. `mask=False` untuk URL (objek analisis)."""
    base = mask_pii(text) if mask else (text or "")
    base = base.strip()
    return base[:max_len]


def sha256_hex(text: str) -> str:
    """SHA-256 hex dari string (untuk deteksi duplikat input)."""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()
