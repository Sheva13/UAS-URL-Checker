"""Unduh dan perbarui blocklist domain phishing lokal.

Jalankan dari folder ``backend``::

    python -m scripts.download_blocklist
    python -m scripts.download_blocklist --limit 100000
    python -m scripts.download_blocklist --dry-run

Sumber default adalah daftar domain aktif Phishing.Database. Script hanya
mengunduh teks daftar domain, tidak pernah membuka domain yang ada di dalamnya.
Entri lama di file tujuan dipertahankan, sehingga contoh domain untuk test tidak
hilang saat blocklist diperbarui.

Keluaran bersifat atomik: file sementara ditulis lebih dulu, lalu
``os.replace`` agar pembaca tidak pernah melihat file setengah jadi.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import random
import re
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL = (
    "https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/"
    "master/phishing-domains-ACTIVE.txt"
)
DEFAULT_OUTPUT = (
    Path(__file__).resolve().parent.parent / "app" / "data" / "blocklist" / "blocklist.txt"
)
DEFAULT_LIMIT = 50_000
DEFAULT_TIMEOUT = 60.0
DEFAULT_MAX_BYTES = 64 * 1024 * 1024
HEADER = (
    "# Blocklist phishing lokal (satu domain per baris). Komentar (#) diabaikan.\n"
    "# Dibuat oleh scripts/download_blocklist.py; jangan edit manual.\n"
)

_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def normalize_domain(raw: str) -> str | None:
    """Normalisasi satu baris menjadi domain valid, atau ``None`` bila tidak valid.

    Hanya menerima domain ASCII (termasuk punycode ``xn--``). Skema, path,
    wildcard, alamat IP, dan label kosong ditolak agar blocklist tidak memuat
    entri yang tidak pernah cocok dengan host hasil parsing URL.
    """
    value = (raw or "").strip().lower().rstrip(".")
    if not value or value.startswith("#"):
        return None
    if "://" in value or "/" in value or "@" in value or "*" in value:
        return None
    if len(value) > 253:
        return None

    try:
        ipaddress.ip_address(value)
        return None  # blocklist berbasis domain, bukan IP
    except ValueError:
        pass

    labels = value.split(".")
    if len(labels) < 2:
        return None
    if any(not _LABEL_RE.fullmatch(label) for label in labels):
        return None
    return value


def parse_domain_lines(text: str) -> set[str]:
    """Ambil semua domain valid dan unik dari teks daftar."""
    domains: set[str] = set()
    for line in text.splitlines():
        domain = normalize_domain(line)
        if domain is not None:
            domains.add(domain)
    return domains


def read_existing(path: Path) -> set[str]:
    """Baca domain yang sudah ada di file tujuan (bila file belum ada: kosong)."""
    if not path.exists():
        return set()
    try:
        return parse_domain_lines(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SystemExit(f"Gagal membaca blocklist lama {path}: {exc}") from exc


def select_domains(domains: set[str], limit: int, seed: int) -> set[str]:
    """Pilih maksimal ``limit`` domain secara deterministik (0 = semua)."""
    if limit <= 0 or len(domains) <= limit:
        return set(domains)
    # Sort dulu agar hasil sample tidak bergantung pada urutan set/hash.
    return set(random.Random(seed).sample(sorted(domains), limit))


def download_text(url: str, *, timeout: float, max_bytes: int) -> str:
    """Unduh teks HTTPS dengan batas ukuran; redirect ke non-HTTPS ditolak."""
    if not url.lower().startswith("https://"):
        raise SystemExit("URL blocklist harus memakai HTTPS.")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "PhishLens-blocklist/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            final_url = response.geturl()
            if not final_url.lower().startswith("https://"):
                raise SystemExit("Redirect blocklist keluar dari HTTPS.")
            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise SystemExit(f"Respons melebihi batas {max_bytes} byte.")
                chunks.append(chunk)
    except urllib.error.URLError as exc:
        raise SystemExit(f"Gagal mengunduh blocklist: {exc}") from exc

    try:
        return b"".join(chunks).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"Blocklist bukan UTF-8 valid: {exc}") from exc


def write_blocklist(path: Path, domains: set[str]) -> None:
    """Tulis blocklist secara atomik dengan header dan urutan alfabet."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(HEADER)
            for domain in sorted(domains):
                fh.write(domain + "\n")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Unduh blocklist domain phishing lokal.")
    parser.add_argument("--url", default=DEFAULT_URL, help="URL HTTPS daftar domain.")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"File blocklist tujuan (default: {DEFAULT_OUTPUT}).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"Maksimal domain baru yang diambil (default: {DEFAULT_LIMIT}; 0 = semua).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Seed sampling deterministik.")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Timeout unduhan detik (default: {DEFAULT_TIMEOUT}).",
    )
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=DEFAULT_MAX_BYTES,
        help=f"Batas ukuran respons byte (default: {DEFAULT_MAX_BYTES}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Unduh dan tampilkan statistik tanpa menulis file.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.limit < 0:
        raise SystemExit("--limit tidak boleh negatif.")
    if args.timeout <= 0:
        raise SystemExit("--timeout harus > 0.")
    if args.max_bytes <= 0:
        raise SystemExit("--max-bytes harus > 0.")

    print(f"[blocklist] unduh {args.url}")
    text = download_text(args.url, timeout=args.timeout, max_bytes=args.max_bytes)
    downloaded = parse_domain_lines(text)
    raw_lines = sum(
        1 for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")
    )
    existing = read_existing(args.output)
    selected = select_domains(downloaded, args.limit, args.seed) | existing

    print(f"[blocklist] baris data: {raw_lines}, domain valid unik: {len(downloaded)}")
    print(f"[blocklist] domain lama dipertahankan: {len(existing)}")
    print(f"[blocklist] akan ditulis: {len(selected)} domain")

    if args.dry_run:
        print("[blocklist] dry-run: file tidak diubah.")
        return 0

    write_blocklist(args.output, selected)
    print(f"[blocklist] selesai -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
