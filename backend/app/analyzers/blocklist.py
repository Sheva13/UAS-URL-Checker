"""Blocklist lokal (T2.5).

Blocklist disimpan sebagai file teks (satu domain per baris, `#` = komentar) di
``app/data/blocklist/blocklist.txt``. Loader meng-cache hasil baca berdasarkan
mtime file, sehingga aman dipanggil sering tanpa membaca disk berulang.
"""

from datetime import UTC, datetime
from pathlib import Path

from app.analyzers.base import Indicator

_BLOCKLIST_PATH = Path(__file__).resolve().parent.parent / "data" / "blocklist" / "blocklist.txt"

# Cache sederhana: (mtime, set_domains).
_cache: tuple[float, set[str]] = (-1.0, set())


def load_blocklist(path: Path | None = None) -> set[str]:
    """Muat domain blocklist (lowercase). Reload bila file berubah."""
    global _cache
    p = path or _BLOCKLIST_PATH
    try:
        mtime = p.stat().st_mtime
    except FileNotFoundError:
        return set()
    if _cache[0] == mtime and path is None:
        return _cache[1]
    domains: set[str] = set()
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip().lower()
            if line and not line.startswith("#"):
                domains.add(line)
    if path is None:
        _cache = (mtime, domains)
    return domains


def is_blocklisted(host: str, path: Path | None = None) -> bool:
    """True bila host (atau domain terdaftar-nya) ada di blocklist."""
    host = (host or "").lower().strip(".")
    if not host:
        return False
    domains = load_blocklist(path)
    if host in domains:
        return True
    # cocokkan juga domain terdaftar (dua label terakhir)
    labels = [p for p in host.split(".") if p]
    if len(labels) > 2:
        return ".".join(labels[-2:]) in domains
    return False


def blocklist_stats(path: Path | None = None) -> tuple[int, datetime | None]:
    """Jumlah domain dan waktu file terakhir diubah (UTC).

    ``(0, None)`` bila file blocklist tidak ada atau tidak bisa dibaca, sehingga
    endpoint ``/model/info`` tetap aman dipanggil.
    """
    p = path or _BLOCKLIST_PATH
    try:
        mtime = p.stat().st_mtime
        domains = load_blocklist(p)
    except OSError:
        return 0, None
    return len(domains), datetime.fromtimestamp(mtime, tz=UTC)


def blocklist_indicator(host: str, path: Path | None = None) -> Indicator | None:
    """Kembalikan indikator URL_BLOCKLIST_HIT bila host ada di blocklist."""
    if is_blocklisted(host, path):
        return Indicator(
            code="URL_BLOCKLIST_HIT",
            category="intel",
            severity="critical",
            weight=60,
            title="Domain ada di blocklist",
            description="Domain ini terdaftar pada blocklist phishing lokal.",
            evidence=host,
        )
    return None
