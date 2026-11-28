"""Siapkan dataset latih PhishLens dari data mentah.

Jalankan dari folder ``backend``:

    python -m ml.prepare_data --dataset text
    python -m ml.prepare_data --dataset url --download

Skrip ini tidak membuka URL target. Untuk dataset URL, ``--download`` hanya
mengunduh daftar URL publik (Phishing.Database, OpenPhish, Tranco), bukan isi
halaman. Output JSONL ditulis ke ``ml/datasets/processed/`` (gitignored).

Catatan penting soal teks: runtime memanggil ``predict_text(body_text)`` untuk
email, jadi training email memakai kolom ``body`` saja (tanpa subjek) agar
distribusi train dan inferensi sama. SMS dan pesan sintetis memakai teks penuh.
"""

import argparse
import csv
import hashlib
import http.client
import ipaddress
import json
import random
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from app.analyzers.features import registered_domain

ML_DIR = Path(__file__).resolve().parent
DEFAULT_RAW_DIR = ML_DIR / "datasets" / "raw"
DEFAULT_PROCESSED_DIR = ML_DIR / "datasets" / "processed"
TEXT_ID_PATH = ML_DIR / "datasets" / "text_id.jsonl"

# CSV per-sumber dari Kaggle "Phishing Email Dataset" yang body-nya masih
# mentah. File gabungan ``phishing_email.csv`` tidak dipakai karena kolom
# ``text_combined`` sudah dinormalisasi, berbeda dari input runtime.
# ``Enron.csv`` dan ``Ling.csv`` juga tidak dipakai: body keduanya sudah
# di-tokenisasi (huruf kecil, tanda baca dipisah spasi), sedangkan runtime
# menerima body email mentah. Memakainya membuat model belajar artifak.
EMAIL_SOURCES: tuple[tuple[str, str], ...] = (
    ("CEAS_08", "phishing_email/CEAS_08.csv"),
    ("Nazario", "phishing_email/Nazario.csv"),
    ("Nigerian_Fraud", "phishing_email/Nigerian_Fraud.csv"),
    ("SpamAssasin", "phishing_email/SpamAssasin.csv"),
)
SMS_PATH = Path("sms") / "SMSSpamCollection"

PHISHING_DB_URL = (
    "https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/"
    "master/phishing-links-ACTIVE.txt"
)
OPENPHISH_URL = "https://raw.githubusercontent.com/openphish/public_feed/refs/heads/main/feed.txt"
TRANCO_URL = "https://tranco-list.eu/download/daily/top-1m.csv.zip"

PHISHING_DB_FILE = "phishing-links-ACTIVE.txt"
OPENPHISH_FILE = "openphish-feed.txt"
TRANCO_FILE = "tranco-top-1m.csv"

# Unduhan dataset bisa gagal karena DNS/koneksi sesaat. Coba ulang beberapa
# kali dengan backoff linear sebelum menyerah.
DOWNLOAD_ATTEMPTS = 3
DOWNLOAD_BACKOFF_SECONDS = 3.0

BENIGN_PATHS: tuple[str, ...] = (
    "",
    "/",
    "/about",
    "/contact",
    "/products",
    "/search?q=shoes",
    "/news",
    "/help/faq",
    "/category/electronics",
    "/blog/2026/update",
    "/pricing",
)

_WS_RE = re.compile(r"\s+")
_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://")
_HOST_RE = re.compile(r"^[a-z0-9._-]+$")
_SPLIT_NAMES = ("train", "val", "test")


@dataclass(slots=True)
class TextRecord:
    text: str
    label: int
    source: str
    lang: str
    key: str = ""
    record_id: str = ""
    # ID family/template. Bila diisi, semua varian dari group yang sama
    # ditempatkan di split yang sama agar evaluasi tidak bocor.
    group: str = ""
    sources: list[str] = field(default_factory=list)
    duplicate_count: int = 0


@dataclass(slots=True)
class SourceStats:
    read: int = 0
    empty: int = 0
    invalid_label: int = 0
    invalid_text: int = 0
    duplicate: int = 0
    kept: int = 0

    def as_dict(self) -> dict[str, int]:
        return {
            "read": self.read,
            "empty": self.empty,
            "invalid_label": self.invalid_label,
            "invalid_text": self.invalid_text,
            "duplicate": self.duplicate,
            "kept": self.kept,
        }


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _split_bucket(key: str) -> str:
    """80/10/10 deterministik berbasis hash, bukan urutan baca file."""
    bucket = int(_sha256_text(key)[:8], 16) % 100
    if bucket < 80:
        return "train"
    if bucket < 90:
        return "val"
    return "test"


def normalize_text(text: str) -> str:
    """Kunci dedupe: huruf kecil dan spasi dirapikan, teks asli tetap disimpan."""
    return _WS_RE.sub(" ", text).strip().lower()


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    tmp.replace(path)


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False))
            fh.write("\n")
    tmp.replace(path)


def _iter_lines(path: Path):
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            yield line.strip()


def _stats_for(stats: dict[str, SourceStats], source: str) -> SourceStats:
    return stats.setdefault(source, SourceStats())


def load_email_csv(path: Path, source: str, stats: dict[str, SourceStats]) -> list[TextRecord]:
    """Baca satu CSV per-sumber; hanya kolom ``body`` yang dipakai."""
    records: list[TextRecord] = []
    source_stats = _stats_for(stats, source)
    csv.field_size_limit(sys.maxsize)
    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        columns = set(reader.fieldnames or [])
        if "body" not in columns or "label" not in columns:
            raise ValueError(f"{path}: kolom 'body'/'label' tidak ditemukan")
        for row in reader:
            source_stats.read += 1
            label_raw = (row.get("label") or "").strip()
            if label_raw not in {"0", "1"}:
                source_stats.invalid_label += 1
                continue
            body = (row.get("body") or "").strip()
            if not body:
                source_stats.empty += 1
                continue
            records.append(
                TextRecord(
                    text=body,
                    label=int(label_raw),
                    source=source,
                    lang="en",
                    sources=[source],
                )
            )
    return records


def load_sms(path: Path, stats: dict[str, SourceStats]) -> list[TextRecord]:
    """Baca SMSSpamCollection (TSV: ``ham|spam<TAB>teks``)."""
    records: list[TextRecord] = []
    source_stats = _stats_for(stats, "sms")
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            source_stats.read += 1
            label_raw, separator, text = line.rstrip("\n").partition("\t")
            label_name = label_raw.strip().lower()
            if not separator or label_name not in {"ham", "spam"}:
                source_stats.invalid_label += 1
                continue
            text = text.strip()
            if not text:
                source_stats.empty += 1
                continue
            records.append(
                TextRecord(
                    text=text,
                    label=1 if label_name == "spam" else 0,
                    source="sms",
                    lang="en",
                    sources=["sms"],
                )
            )
    return records


def load_indonesian(path: Path, stats: dict[str, SourceStats]) -> list[TextRecord]:
    """Baca pesan Indonesia sintetis (JSONL: ``{"text": ..., "label": 0|1}``)."""
    records: list[TextRecord] = []
    source_stats = _stats_for(stats, "id_synthetic")
    with path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            source_stats.read += 1
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: JSON tidak valid ({exc})") from exc
            if not isinstance(payload, dict):
                raise ValueError(f"{path}:{line_no}: baris JSONL harus objek")
            label = payload.get("label")
            text = payload.get("text")
            if not isinstance(label, int) or isinstance(label, bool) or label not in (0, 1):
                source_stats.invalid_label += 1
                continue
            if not isinstance(text, str):
                source_stats.invalid_text += 1
                continue
            text = text.strip()
            if not text:
                source_stats.empty += 1
                continue
            group = payload.get("group")
            records.append(
                TextRecord(
                    text=text,
                    label=label,
                    source="id_synthetic",
                    lang="id",
                    group=group.strip() if isinstance(group, str) else "",
                    sources=["id_synthetic"],
                )
            )
    return records


def dedupe_text(
    records: list[TextRecord], stats: dict[str, SourceStats]
) -> tuple[list[TextRecord], int]:
    """Buang teks kosong/duplikat dan buang teks yang punya label konflik."""
    by_key: dict[str, TextRecord] = {}
    conflicts: set[str] = set()
    for record in records:
        key = normalize_text(record.text)
        if not key:
            _stats_for(stats, record.source).empty += 1
            continue
        existing = by_key.get(key)
        if existing is None:
            record.key = key
            record.record_id = _sha256_text(key)[:16]
            by_key[key] = record
            continue
        _stats_for(stats, record.source).duplicate += 1
        if existing.label != record.label:
            conflicts.add(key)
            continue
        existing.duplicate_count += 1
        if record.source not in existing.sources:
            existing.sources.append(record.source)

    for key in conflicts:
        by_key.pop(key, None)

    kept = list(by_key.values())
    for record in kept:
        _stats_for(stats, record.source).kept += 1
    return kept, len(conflicts)


def split_text(records: list[TextRecord], seed: int) -> dict[str, list[TextRecord]]:
    splits: dict[str, list[TextRecord]] = {name: [] for name in _SPLIT_NAMES}
    for record in records:
        if record.group:
            # Semua varian dari template yang sama harus satu split; kalau tidak,
            # metrik test hanya mengukur hafalan template.
            key = f"text:{seed}:group:{record.group}"
        else:
            key = f"text:{seed}:{record.source}:{record.label}:{record.record_id}"
        bucket = _split_bucket(key)
        splits[bucket].append(record)
    for name in _SPLIT_NAMES:
        splits[name].sort(key=lambda item: item.record_id)
    return splits


def _split_summary(records_by_split: dict[str, list]) -> dict[str, dict]:
    summary: dict[str, dict] = {}
    for name in _SPLIT_NAMES:
        records = records_by_split[name]
        summary[name] = {
            "total": len(records),
            "by_label": {str(k): v for k, v in sorted(Counter(r.label for r in records).items())},
            "by_source": dict(sorted(Counter(r.source for r in records).items())),
        }
    return summary


def build_text_dataset(raw_dir: Path, processed_dir: Path, seed: int) -> dict:
    stats: dict[str, SourceStats] = {}
    records: list[TextRecord] = []

    for source, relative_path in EMAIL_SOURCES:
        path = raw_dir / relative_path
        if not path.exists():
            raise SystemExit(
                f"Dataset teks tidak ditemukan: {path}\n"
                "Letakkan CSV Kaggle di backend/ml/datasets/raw/phishing_email/."
            )
        records.extend(load_email_csv(path, source, stats))

    sms_path = raw_dir / SMS_PATH
    if sms_path.exists():
        records.extend(load_sms(sms_path, stats))
    else:
        print(f"[prepare] lewati SMS: {sms_path} tidak ada")

    if TEXT_ID_PATH.exists():
        records.extend(load_indonesian(TEXT_ID_PATH, stats))
    else:
        print(f"[prepare] lewati pesan Indonesia: {TEXT_ID_PATH} tidak ada (opsional)")

    unique_records, conflict_groups = dedupe_text(records, stats)
    splits = split_text(unique_records, seed)

    for name in _SPLIT_NAMES:
        write_jsonl(
            processed_dir / f"text_{name}.jsonl",
            [
                {
                    "id": record.record_id,
                    "text": record.text,
                    "label": record.label,
                    "source": record.source,
                    "lang": record.lang,
                    "sources": record.sources,
                    "duplicate_count": record.duplicate_count,
                }
                for record in splits[name]
            ],
        )

    summary = {
        "generated_at": _now(),
        "seed": seed,
        "note": (
            "Teks email memakai body saja agar sama dengan predict_text(body_text); "
            "label 1 = phishing/spam, 0 = ham/aman."
        ),
        "raw_records": len(records),
        "unique_records": len(unique_records),
        "conflict_groups_removed": conflict_groups,
        "sources": {name: value.as_dict() for name, value in sorted(stats.items())},
        "splits": _split_summary(splits),
    }
    write_json(processed_dir / "text_stats.json", summary)

    print(
        f"[prepare] teks: {len(records)} baris -> {len(unique_records)} unik "
        f"(konflik label dibuang: {conflict_groups})"
    )
    for name in _SPLIT_NAMES:
        print(f"[prepare]   {name}: {len(splits[name])}")
    return summary


def _download_once(url: str, tmp: Path, timeout: int) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "PhishLens-ML/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        with tmp.open("wb") as fh:
            shutil.copyfileobj(response, fh, length=1024 * 1024)


def _is_retryable_download_error(exc: BaseException) -> bool:
    """Gangguan jaringan sementara layak dicoba ulang; balasan 4xx tidak."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or exc.code >= 500
    # URLError (termasuk DNS) adalah turunan OSError; IncompleteRead adalah
    # turunan http.client.HTTPException.
    return isinstance(exc, (OSError, http.client.HTTPException))


def download_file(
    url: str, destination: Path, timeout: int = 120, attempts: int = DOWNLOAD_ATTEMPTS
) -> None:
    """Unduh ``url`` ke ``destination``, mencoba ulang saat jaringan terganggu.

    DNS sesaat, koneksi terputus di tengah unduhan, dan balasan 5xx/429 dicoba
    ulang dengan backoff linear. File ``.part`` selalu dibersihkan supaya
    unduhan setengah jadi tidak pernah dianggap lengkap.
    """
    if attempts < 1:
        raise ValueError("attempts minimal 1")
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    print(f"[prepare] unduh {url}")

    last_error: BaseException | str | None = None
    for attempt in range(1, attempts + 1):
        tmp.unlink(missing_ok=True)
        try:
            _download_once(url, tmp, timeout)
        except (OSError, http.client.HTTPException, ValueError) as exc:
            if isinstance(exc, urllib.error.HTTPError):
                exc.close()
            tmp.unlink(missing_ok=True)
            last_error = exc
            if not _is_retryable_download_error(exc) or attempt == attempts:
                break
        else:
            if tmp.stat().st_size > 0:
                tmp.replace(destination)
                print(f"[prepare]   tersimpan: {destination} ({destination.stat().st_size:,} byte)")
                return
            tmp.unlink(missing_ok=True)
            last_error = f"Unduhan kosong: {url}"
            if attempt == attempts:
                break

        delay = DOWNLOAD_BACKOFF_SECONDS * attempt
        print(
            f"[prepare]   gagal: {last_error}; coba lagi "
            f"{attempt + 1}/{attempts} dalam {delay:.0f} detik"
        )
        time.sleep(delay)

    raise SystemExit(f"Gagal mengunduh {url} setelah {attempt} percobaan: {last_error}")


def download_url_datasets(raw_dir: Path) -> Path:
    url_dir = raw_dir / "url"
    url_dir.mkdir(parents=True, exist_ok=True)

    phishing_path = url_dir / PHISHING_DB_FILE
    if not phishing_path.exists():
        download_file(PHISHING_DB_URL, phishing_path, timeout=300)
    else:
        print(f"[prepare] sudah ada: {phishing_path}")

    openphish_path = url_dir / OPENPHISH_FILE
    if not openphish_path.exists():
        download_file(OPENPHISH_URL, openphish_path)
    else:
        print(f"[prepare] sudah ada: {openphish_path}")

    tranco_path = url_dir / TRANCO_FILE
    if not tranco_path.exists():
        zip_path = url_dir / "tranco-top-1m.csv.zip"
        download_file(TRANCO_URL, zip_path)
        try:
            with zipfile.ZipFile(zip_path) as archive:
                members = [name for name in archive.namelist() if name.endswith(".csv")]
                if len(members) != 1:
                    raise SystemExit(f"Zip Tranco tidak berisi tepat satu CSV: {members}")
                with archive.open(members[0]) as source, tranco_path.open("wb") as target:
                    shutil.copyfileobj(source, target)
        except zipfile.BadZipFile as exc:
            raise SystemExit(f"File zip Tranco rusak: {exc}") from exc
        print(f"[prepare]   diekstrak: {tranco_path}")
    else:
        print(f"[prepare] sudah ada: {tranco_path}")
    return url_dir


def normalize_url(raw: str) -> str | None:
    """Samakan dengan ``app.analyzer._normalize_url`` agar fitur train = inferensi.

    Hanya strip dan skema default ``http://`` (bukan https), path/fragmen tidak
    diubah. Host dan skema boleh tetap berhuruf besar karena
    ``extract_url_features`` sudah menormalkannya.
    """
    candidate = raw.strip()
    if not candidate:
        return None
    if not _SCHEME_RE.match(candidate):
        candidate = "http://" + candidate
    if len(candidate) > 2048:
        return None
    try:
        parts = urlsplit(candidate)
        _ = parts.port  # validasi port (ValueError untuk port tidak sah)
    except ValueError:
        return None

    if parts.scheme.lower() not in {"http", "https"}:
        return None
    host = (parts.hostname or "").lower().rstrip(".")
    if not host or "." not in host or not _HOST_RE.fullmatch(host):
        return None
    if _is_internal_host(host):
        return None
    return candidate


def _url_key(url: str) -> str:
    """Kunci dedupe: skema/host/userinfo dinormalkan, path/fragmen dipertahankan."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    netloc = host
    if parts.port is not None:
        netloc = f"{host}:{parts.port}"
    if parts.username:
        userinfo = parts.username
        if parts.password:
            userinfo = f"{userinfo}:{parts.password}"
        netloc = f"{userinfo}@{netloc}"
    return urlunsplit((parts.scheme.lower(), netloc, parts.path, parts.query, parts.fragment))


def _is_internal_host(host: str) -> bool:
    if host == "localhost" or host.endswith(
        (".localhost", ".local", ".internal", ".test", ".invalid", ".example")
    ):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return (
        address.is_private
        or address.is_loopback
        or address.is_reserved
        or address.is_link_local
        or address.is_multicast
        or address.is_unspecified
    )


def _collect_urls(paths: list[Path], per_domain: int, seed: int) -> tuple[list[str], dict]:
    by_group: dict[str, list[str]] = defaultdict(list)
    seen: set[str] = set()
    stats = Counter()
    for path in paths:
        for line in _iter_lines(path):
            if not line or line.startswith("#"):
                continue
            url = normalize_url(line)
            if url is None:
                stats["dropped_invalid"] += 1
                continue
            key = _url_key(url)
            if key in seen:
                stats["dropped_duplicate"] += 1
                continue
            seen.add(key)
            group = registered_domain(urlsplit(url).hostname or "")
            by_group[group].append(url)

    rng = random.Random(seed)
    selected: list[str] = []
    for group in sorted(by_group):
        candidates = by_group[group]
        rng.shuffle(candidates)
        selected.extend(candidates[:per_domain])
    stats["groups"] = len(by_group)
    return selected, dict(stats)


def _load_tranco_domains(path: Path) -> list[str]:
    domains: list[str] = []
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        for row in reader:
            if len(row) < 2:
                continue
            domain = row[1].strip().lower().rstrip(".")
            if domain:
                domains.append(domain)
    return domains


def _build_benign_urls(domains: list[str], per_domain: int, seed: int, limit: int) -> list[str]:
    """Buat variasi URL dari domain Tranco, berhenti setelah ``limit`` URL."""
    rng = random.Random(seed)
    shuffled = list(domains)
    rng.shuffle(shuffled)
    selected: list[str] = []
    seen: set[str] = set()
    for domain in shuffled:
        if len(selected) >= limit:
            break
        host = domain
        if not host or "/" in host or "." not in host:
            continue
        count = rng.randint(1, max(1, per_domain))
        paths = rng.sample(BENIGN_PATHS, k=min(count, len(BENIGN_PATHS)))
        for path in paths:
            scheme = "https" if rng.random() < 0.85 else "http"
            netloc = f"www.{host}" if rng.random() < 0.25 and not host.startswith("www.") else host
            url = normalize_url(f"{scheme}://{netloc}{path}")
            if url is None:
                continue
            key = _url_key(url)
            if key in seen:
                continue
            seen.add(key)
            selected.append(url)
    return selected


def build_url_dataset(
    raw_dir: Path, processed_dir: Path, seed: int, args: argparse.Namespace
) -> dict:
    url_dir = raw_dir / "url"
    phishing_path = url_dir / PHISHING_DB_FILE
    tranco_path = url_dir / TRANCO_FILE
    missing = [str(path) for path in (phishing_path, tranco_path) if not path.exists()]
    if missing:
        raise SystemExit(
            "Dataset URL belum lengkap: " + ", ".join(missing) + "\n"
            "Jalankan: python -m ml.prepare_data --dataset url --download"
        )

    phishing_urls, phishing_stats = _collect_urls(
        [phishing_path], args.phishing_urls_per_domain, seed
    )
    print(f"[prepare] URL phishing: {len(phishing_urls)} (setelah batas per domain)")

    domains = _load_tranco_domains(tranco_path)
    benign_urls = _build_benign_urls(
        domains, args.benign_urls_per_domain, seed, limit=args.max_per_class * 3
    )
    print(f"[prepare] URL benign: {len(benign_urls)} dari {len(domains)} domain Tranco")

    phishing_keys = {_url_key(url) for url in phishing_urls}
    benign_keys = {_url_key(url) for url in benign_urls}
    overlap = phishing_keys & benign_keys
    if overlap:
        phishing_urls = [url for url in phishing_urls if _url_key(url) not in overlap]
        benign_urls = [url for url in benign_urls if _url_key(url) not in overlap]
        print(f"[prepare] buang {len(overlap)} URL yang muncul di kedua kelas")

    # Domain yang punya URL di kedua kelas tidak dibuang: satu domain bisa
    # memiliki halaman sah sekaligus halaman phishing. Group split memastikan
    # domain yang sama tidak muncul di train dan test sekaligus.
    phishing_groups = {registered_domain(urlsplit(url).hostname or "") for url in phishing_urls}
    benign_groups = {registered_domain(urlsplit(url).hostname or "") for url in benign_urls}
    conflicting_groups = phishing_groups & benign_groups
    print(f"[prepare] domain dengan kedua label (dibiarkan): {len(conflicting_groups)}")

    phishing_pool_size = len(phishing_urls)
    benign_pool_size = len(benign_urls)
    per_class = min(args.max_per_class, phishing_pool_size, benign_pool_size)
    if per_class == 0:
        raise SystemExit("Tidak ada cukup URL untuk membuat dataset seimbang.")

    rng = random.Random(seed)
    phishing_urls = rng.sample(phishing_urls, per_class)
    benign_urls = rng.sample(benign_urls, per_class)
    print(f"[prepare] ambil {per_class} URL per kelas")

    splits: dict[str, list[dict]] = {name: [] for name in _SPLIT_NAMES}
    for url, label, source in [
        *((url, 1, "phishing_database") for url in phishing_urls),
        *((url, 0, "tranco") for url in benign_urls),
    ]:
        group = registered_domain(urlsplit(url).hostname or "")
        bucket = _split_bucket(f"url:{seed}:{group}")
        splits[bucket].append({"url": url, "label": label, "source": source, "group": group})

    for name in _SPLIT_NAMES:
        splits[name].sort(key=lambda item: item["url"])

    internal_groups = {item["group"] for name in _SPLIT_NAMES for item in splits[name]}
    internal_keys = {_url_key(item["url"]) for name in _SPLIT_NAMES for item in splits[name]}
    external: list[dict] = []
    external_stats: dict = {"available": False}
    openphish_path = url_dir / OPENPHISH_FILE
    if openphish_path.exists():
        external_stats["available"] = True
        external_seen: set[str] = set()
        for line in _iter_lines(openphish_path):
            url = normalize_url(line)
            if url is None:
                continue
            key = _url_key(url)
            if key in internal_keys or key in external_seen:
                continue
            group = registered_domain(urlsplit(url).hostname or "")
            if group in internal_groups:
                continue
            external_seen.add(key)
            external.append({"url": url, "label": 1, "source": "openphish", "group": group})
        external.sort(key=lambda item: item["url"])
        external_stats["kept"] = len(external)
        external_stats["note"] = "Hanya URL yang domainnya tidak ada di train/val/test."
    write_jsonl(processed_dir / "url_external.jsonl", external)

    for name in _SPLIT_NAMES:
        write_jsonl(processed_dir / f"url_{name}.jsonl", splits[name])

    summary = {
        "generated_at": _now(),
        "seed": seed,
        "max_per_class": args.max_per_class,
        "phishing_urls_per_domain": args.phishing_urls_per_domain,
        "benign_urls_per_domain": args.benign_urls_per_domain,
        "phishing_stats": phishing_stats,
        "groups_with_both_labels": len(conflicting_groups),
        "groups_with_both_labels_note": (
            "Dibiarkan karena satu domain bisa punya halaman sah dan phishing; "
            "group split mencegah kebocoran lintas split."
        ),
        "n_phishing_pool": phishing_pool_size,
        "n_benign_pool": benign_pool_size,
        "n_per_class": per_class,
        "splits": {
            name: {
                "total": len(splits[name]),
                "by_label": {
                    str(k): v
                    for k, v in sorted(Counter(item["label"] for item in splits[name]).items())
                },
                "by_source": dict(sorted(Counter(item["source"] for item in splits[name]).items())),
            }
            for name in _SPLIT_NAMES
        },
        "external_openphish": external_stats,
    }
    write_json(processed_dir / "url_stats.json", summary)

    for name in _SPLIT_NAMES:
        print(f"[prepare]   {name}: {len(splits[name])}")
    if external:
        print(f"[prepare]   external OpenPhish: {len(external)}")
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Siapkan dataset latih PhishLens.")
    parser.add_argument(
        "--dataset",
        choices=("text", "url", "all"),
        default="text",
        help="Jenis dataset yang disiapkan (default: text).",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Unduh dataset URL publik (hanya untuk --dataset url/all).",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help=f"Folder data mentah (default: {DEFAULT_RAW_DIR}).",
    )
    parser.add_argument(
        "--processed-dir",
        type=Path,
        default=DEFAULT_PROCESSED_DIR,
        help=f"Folder output JSONL (default: {DEFAULT_PROCESSED_DIR}).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Seed split (default: 42).")
    parser.add_argument(
        "--max-per-class",
        type=int,
        default=20000,
        help="Batas URL per kelas setelah dibersihkan (default: 20000).",
    )
    parser.add_argument(
        "--phishing-urls-per-domain",
        type=int,
        default=5,
        help="Batas URL phishing per registered domain (default: 5).",
    )
    parser.add_argument(
        "--benign-urls-per-domain",
        type=int,
        default=3,
        help="Batas URL benign per domain Tranco (default: 3).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.download and args.dataset == "text":
        raise SystemExit("--download hanya berlaku untuk --dataset url/all.")
    if args.max_per_class < 1:
        raise SystemExit("--max-per-class harus >= 1.")
    if args.phishing_urls_per_domain < 1:
        raise SystemExit("--phishing-urls-per-domain harus >= 1.")
    if args.benign_urls_per_domain < 1:
        raise SystemExit("--benign-urls-per-domain harus >= 1.")

    args.raw_dir = args.raw_dir.resolve()
    args.processed_dir = args.processed_dir.resolve()
    args.processed_dir.mkdir(parents=True, exist_ok=True)

    if args.dataset in {"text", "all"}:
        print("[prepare] === dataset teks ===")
        build_text_dataset(args.raw_dir, args.processed_dir, args.seed)

    if args.dataset in {"url", "all"}:
        print("[prepare] === dataset URL ===")
        if args.download:
            download_url_datasets(args.raw_dir)
        build_url_dataset(args.raw_dir, args.processed_dir, args.seed, args)

    print(f"[prepare] selesai. Output: {args.processed_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
