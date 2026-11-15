"""Threat intel (T2.4): umur domain (WHOIS) + TLS, dengan cache `domain_cache`.

Prinsip penting:
- Semua akses jaringan lewat :mod:`app.core.safe_net` (anti-SSRF, timeout).
- Kegagalan jaringan/kuping TIDAK menggagalkan scan -> indikator dianggap
  tidak tersedia (tanpa penalti).
- Cache ditulis dengan ``INSERT ... ON CONFLICT DO UPDATE`` agar dua request
  domain yang sama secara bersamaan tidak memicu error duplicate key.
- Tahan input aneh: hasil WHOIS bisa list/naive-datetime/None.
"""

from datetime import UTC, datetime
from urllib.parse import urlsplit

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.analyzers.base import AnalyzerResult, Indicator
from app.analyzers.blocklist import blocklist_indicator
from app.analyzers.features import registered_domain
from app.core import safe_net

CACHE_TTL_SECONDS = 24 * 3600


def _to_aware_utc(dt):
    """Normalisasi objek tanggal (naive -> aware UTC). None bila tak bisa."""
    if isinstance(dt, (list, tuple)):
        dt = dt[0] if dt else None
    if not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _default_whois(domain: str):
    """Ambil creation_date via python-whois bila tersedia. Return datetime|None.

    Dibungkus try/except supaya error library pihak ketiga tidak menjatuhkan app.
    Pemanggilan diberi batas waktu di `analyze_intel` (lihat `_run_with_timeout`).
    """
    try:
        import whois  # import lokal: dependensi opsional
    except Exception:
        return None
    try:
        record = whois.whois(domain)
        return getattr(record, "creation_date", None)
    except Exception:
        return None


def _run_with_timeout(fn, timeout: float, *args):
    """Jalankan `fn` di thread terpisah dengan batas waktu; error/timeout -> None.

    WHOIS (port 43) bukan HTTP sehingga tidak lewat `safe_net`, tetapi tetap
    dianggap pencarian informasi publik berintensitas rendah (08_SECURITY §5)
    dan DIBATASI waktunya agar tidak menggantung request.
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
    whois_fn=None,
    tls_fn=None,
    whois_timeout: float = 4.0,
) -> AnalyzerResult:
    """Analisis intel untuk satu URL. Mengembalikan indikator intel.

    `whois_fn`/`tls_fn` dapat di-mock pada test agar tak menyentuh jaringan.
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

    # 2) Umur domain (WHOIS) — cache dulu.
    age_days = None
    tls_info = None
    cached = _cache_get(db, domain)
    if cached is not None:
        age_days, tls_info = cached
    else:
        whois_lookup = whois_fn or _default_whois
        try:
            created = (
                whois_lookup(domain)
                if whois_fn is not None
                else _run_with_timeout(whois_lookup, whois_timeout, domain)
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
