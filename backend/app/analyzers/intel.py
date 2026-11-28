"""Threat intel (T2.4): umur domain via RDAP + TLS, dengan cache `domain_cache`.

Prinsip penting:
- Semua akses jaringan lewat :mod:`app.core.safe_net` (anti-SSRF, timeout).
- RDAP dipilih daripada WHOIS port 43 karena RDAP memakai HTTPS sehingga bisa
  melewati validasi `safe_net`; tidak ada dependensi pihak ketiga.
- Kegagalan jaringan/kuping TIDAK menggagalkan scan -> indikator dianggap
  tidak tersedia (tanpa penalti).
- Cache ditulis dengan ``INSERT ... ON CONFLICT DO UPDATE`` agar dua request
  domain yang sama secara bersamaan tidak memicu error duplicate key.
- Tahan input aneh: hasil RDAP bisa list/naive-datetime/None.
"""

import threading
import time
from datetime import UTC, datetime
from urllib.parse import quote, urlsplit

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.analyzers.base import AnalyzerResult, Indicator
from app.analyzers.blocklist import blocklist_indicator
from app.analyzers.features import registered_domain
from app.core import safe_net

CACHE_TTL_SECONDS = 24 * 3600
RDAP_BOOTSTRAP_URL = "https://data.iana.org/rdap/dns.json"
RDAP_FALLBACK_URL = "https://rdap.org/domain/{domain}"
RDAP_BOOTSTRAP_TTL_SECONDS = 24 * 3600
RDAP_BOOTSTRAP_FAILURE_TTL_SECONDS = 3600
_RDAP_REGISTRATION_EVENTS = {"registration", "registered"}

_bootstrap_lock = threading.Lock()
_bootstrap_payload: dict | None = None
_bootstrap_cached_at = 0.0
_bootstrap_failed_until = 0.0


def _to_aware_utc(dt):
    """Normalisasi objek tanggal (naive -> aware UTC). None bila tak bisa."""
    if isinstance(dt, (list, tuple)):
        dt = dt[0] if dt else None
    if not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _parse_rdap_datetime(value) -> datetime | None:
    """Parse tanggal ISO-8601 RDAP (mis. ``2024-01-31T12:00:00Z``) ke UTC."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value:
        return None
    if value.endswith(("Z", "z")):
        value = value[:-1] + "+00:00"
    try:
        return _to_aware_utc(datetime.fromisoformat(value))
    except ValueError:
        return None


def _rdap_event_date(events: list) -> datetime | None:
    """Cari event registration/registered di daftar event RDAP."""
    for event in events:
        if not isinstance(event, dict):
            continue
        action = str(event.get("eventAction", "")).strip().lower()
        if action not in _RDAP_REGISTRATION_EVENTS:
            continue
        created = _parse_rdap_datetime(event.get("eventDate"))
        if created is not None:
            return created
    return None


def _rdap_creation_date(payload: dict | None) -> datetime | None:
    """Ambil tanggal registrasi dari respons RDAP (top-level atau entity)."""
    if not isinstance(payload, dict):
        return None

    events = payload.get("events")
    if isinstance(events, list):
        created = _rdap_event_date(events)
        if created is not None:
            return created

    # Sebagian registry menaruh event registrasi di entity registrant.
    entities = payload.get("entities")
    if isinstance(entities, list):
        for entity in entities:
            if not isinstance(entity, dict):
                continue
            roles = entity.get("roles")
            if not isinstance(roles, list):
                continue
            if not any(str(role).lower() == "registrant" for role in roles):
                continue
            entity_events = entity.get("events")
            if isinstance(entity_events, list):
                created = _rdap_event_date(entity_events)
                if created is not None:
                    return created
    return None


def _reset_rdap_bootstrap_cache() -> None:
    """Kosongkan cache bootstrap RDAP (dipakai test agar tidak bocor antar-test)."""
    global _bootstrap_payload, _bootstrap_cached_at, _bootstrap_failed_until
    with _bootstrap_lock:
        _bootstrap_payload = None
        _bootstrap_cached_at = 0.0
        _bootstrap_failed_until = 0.0


def _load_rdap_bootstrap(*, timeout: float, json_fetch=None) -> dict | None:
    """Muat bootstrap IANA dengan cache sukses 24 jam dan cache gagal 1 jam."""
    global _bootstrap_payload, _bootstrap_cached_at, _bootstrap_failed_until
    now = time.monotonic()
    if _bootstrap_payload is not None and now - _bootstrap_cached_at < RDAP_BOOTSTRAP_TTL_SECONDS:
        return _bootstrap_payload
    if now < _bootstrap_failed_until:
        return None

    with _bootstrap_lock:
        now = time.monotonic()
        if (
            _bootstrap_payload is not None
            and now - _bootstrap_cached_at < RDAP_BOOTSTRAP_TTL_SECONDS
        ):
            return _bootstrap_payload
        if now < _bootstrap_failed_until:
            return None

        fetch = json_fetch or safe_net.fetch_json
        payload = fetch(RDAP_BOOTSTRAP_URL, timeout=timeout)
        if not isinstance(payload, dict):
            _bootstrap_failed_until = time.monotonic() + RDAP_BOOTSTRAP_FAILURE_TTL_SECONDS
            return None
        _bootstrap_payload = payload
        _bootstrap_cached_at = time.monotonic()
        _bootstrap_failed_until = 0.0
        return payload


def _rdap_base_urls(domain: str, bootstrap: dict | None) -> list[str]:
    """Cari base URL RDAP terpanjang yang cocok untuk domain dari bootstrap IANA."""
    if not isinstance(bootstrap, dict):
        return []
    services = bootstrap.get("services")
    if not isinstance(services, list):
        return []

    best_suffix = ""
    best_urls: list[str] = []
    for service in services:
        if not isinstance(service, list) or len(service) != 2:
            continue
        suffixes, urls = service
        if not isinstance(suffixes, list) or not isinstance(urls, list):
            continue
        for suffix in suffixes:
            if not isinstance(suffix, str):
                continue
            suffix = suffix.strip().lower().strip(".")
            if not suffix or not (domain == suffix or domain.endswith("." + suffix)):
                continue
            if len(suffix) > len(best_suffix):
                best_suffix = suffix
                best_urls = []
            if len(suffix) == len(best_suffix):
                best_urls.extend(url for url in urls if isinstance(url, str))

    bases: list[str] = []
    for url in best_urls:
        url = url.strip()
        if not url.startswith("https://"):
            continue
        bases.append(url if url.endswith("/") else url + "/")
    return bases


def _default_rdap(domain: str, *, timeout: float = 4.0, json_fetch=None):
    """Ambil ``creation_date`` via RDAP. Return datetime|None.

    Urutan: IANA bootstrap (cache 24 jam) lalu ``https://rdap.org`` sebagai
    fallback. Semua request HTTPS lewat ``safe_net.fetch_json`` sehingga
    redirect divalidasi ulang per hop dan tidak bisa menembus jaringan internal.
    """
    fetch = json_fetch or safe_net.fetch_json
    deadline = time.monotonic() + timeout
    bootstrap_timeout = min(2.0, max(0.1, timeout / 2))
    bootstrap = _load_rdap_bootstrap(timeout=bootstrap_timeout, json_fetch=fetch)

    candidates = [f"{base}domain/{quote(domain)}" for base in _rdap_base_urls(domain, bootstrap)]
    fallback = RDAP_FALLBACK_URL.format(domain=quote(domain))
    if fallback not in candidates:
        candidates.append(fallback)

    for url in candidates:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        created = _rdap_creation_date(fetch(url, timeout=remaining))
        if created is not None:
            return created
    return None


def _run_with_timeout(fn, timeout: float, *args):
    """Jalankan `fn` di thread terpisah dengan batas waktu; error/timeout -> None.

    RDAP sudah memakai HTTPS lewat `safe_net`, tetapi bootstrap + fallback bisa
    berarti dua request. Batas waktu thread menjaga total latency scan tetap
    terkendali. ``shutdown(wait=False)`` tidak menahan request utama.
    """
    from concurrent.futures import ThreadPoolExecutor

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(fn, *args)
    try:
        return future.result(timeout=timeout)
    except Exception:
        return None
    finally:
        executor.shutdown(wait=False)


def _cache_get(db: Engine | None, domain: str):
    """Ambil (domain_age_days, tls_info, fetched_at) dari cache bila masih segar."""
    if db is None:
        return None
    try:
        row = db.execute(
            text(
                "SELECT domain_age_days, tls_info, fetched_at FROM domain_cache WHERE domain = :d"
            ),
            {"d": domain},
        ).first()
    except Exception:
        return None
    if not row:
        return None
    age, tls_info, fetched_at = row[0], row[1], row[2]
    fetched_aware = _to_aware_utc(fetched_at)
    if fetched_aware is None:
        return None
    if (datetime.now(UTC) - fetched_aware).total_seconds() > CACHE_TTL_SECONDS:
        return None  # kedaluwarsa
    return age, tls_info


def _pg_upsert(db, domain: str, age, tls_info) -> None:
    """Upsert portabel (PostgreSQL & SQLite) ke domain_cache."""
    dialect = db.bind.dialect.name if db.bind is not None else "postgresql"
    if dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as dialect_insert
    else:
        from sqlalchemy.dialects.postgresql import insert as dialect_insert

    stmt = dialect_insert(_domain_cache_table(db)).values(
        domain=domain,
        domain_age_days=age,
        tls_info=tls_info,
        fetched_at=datetime.now(UTC),
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["domain"],
        set_={
            "domain_age_days": age,
            "tls_info": tls_info,
            "fetched_at": datetime.now(UTC),
        },
    )
    db.execute(stmt)


def _domain_cache_table(db):
    """Refleksi ringan tabel domain_cache (agar upsert portabel tanpa import model)."""
    from app.db.models import DomainCache

    return DomainCache.__table__


def _cache_put(db: Engine | None, domain: str, age, tls_info) -> None:
    """Simpan ke cache; kegagalan cache tidak boleh menggagalkan scan."""
    if db is None:
        return
    try:
        _pg_upsert(db, domain, age, tls_info)
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass


def analyze_intel(
    url: str,
    *,
    db=None,
    enable_active_checks: bool = True,
    rdap_fn=None,
    tls_fn=None,
    rdap_timeout: float = 4.0,
) -> AnalyzerResult:
    """Analisis intel untuk satu URL. Mengembalikan indikator intel.

    `rdap_fn`/`tls_fn` dapat di-mock pada test agar tak menyentuh jaringan.
    Jika URL tidak lolos kebijakan safe_net -> kembalikan hasil kosong
    (pemanggil sudah menolak URL tidak aman lebih dulu).
    """
    inds: list[Indicator] = []
    try:
        parts = urlsplit(url if "://" in url else "http://" + url)
        host = (parts.hostname or "").lower()
    except ValueError:
        return AnalyzerResult()

    if not host:
        return AnalyzerResult()

    domain = registered_domain(host)

    # 1) Blocklist lokal (selalu aktif, tanpa jaringan).
    bl = blocklist_indicator(host)
    if bl:
        inds.append(bl)

    if not enable_active_checks:
        return AnalyzerResult(indicators=inds)

    # 2) Umur domain (RDAP) — cache dulu.
    age_days = None
    tls_info = None
    cached = _cache_get(db, domain)
    if cached is not None:
        age_days, tls_info = cached
    else:
        rdap_lookup = rdap_fn or _default_rdap
        try:
            created = (
                rdap_lookup(domain)
                if rdap_fn is not None
                else _run_with_timeout(rdap_lookup, rdap_timeout, domain)
            )
            created_dt = _to_aware_utc(created)
            if created_dt is not None:
                age_days = (datetime.now(UTC) - created_dt).days
        except Exception:
            age_days = None
        tls_fn = tls_fn or (lambda u: safe_net.fetch_tls_info(u))
        try:
            tls_info = tls_fn(url)
        except Exception:
            tls_info = None
        _cache_put(db, domain, age_days, tls_info)

    if age_days is not None and age_days >= 0:
        if age_days < 30:
            inds.append(
                Indicator(
                    "URL_DOMAIN_AGE_NEW",
                    "intel",
                    "high",
                    25,
                    "Domain sangat baru",
                    f"Umur domain {age_days} hari (< 30).",
                )
            )
        elif age_days <= 180:
            inds.append(
                Indicator(
                    "URL_DOMAIN_AGE_YOUNG",
                    "intel",
                    "medium",
                    10,
                    "Domain tergolong muda",
                    f"Umur domain {age_days} hari (30–180).",
                )
            )

    # 3) TLS.
    if isinstance(tls_info, dict) and tls_info.get("valid") is False and tls_info.get("error"):
        inds.append(
            Indicator(
                "URL_TLS_INVALID",
                "intel",
                "high",
                20,
                "Sertifikat TLS bermasalah",
                f"Pemeriksaan TLS gagal: {str(tls_info.get('error'))[:120]}",
            )
        )

    return AnalyzerResult(indicators=inds)
