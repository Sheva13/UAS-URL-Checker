"""Test integrasi PostgreSQL nyata (>SQLite): DDL sungguhan, cascade, upsert anti-race.

Fixture `pg_engine` menyediakan engine PostgreSQL test; test di sini sengaja
meng-commit data nyata (bukan transaksi rollback) untuk membuktikan perilaku
`INSERT ... ON CONFLICT DO UPDATE` di bawah concurrency.
"""

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.analyzers.intel import _cache_put


def test_domain_cache_upsert_update(pg_engine):
    S = sessionmaker(bind=pg_engine)
    s1 = S()
    _cache_put(s1, "upsert-uji.example", 5, {"valid": True})
    s1.close()
    s2 = S()
    _cache_put(s2, "upsert-uji.example", 42, {"valid": False})
    s2.close()
    s3 = S()
    row = s3.execute(
        text("SELECT domain_age_days FROM domain_cache WHERE domain=:d"),
        {"d": "upsert-uji.example"},
    ).first()
    n = s3.execute(
        text("SELECT count(*) FROM domain_cache WHERE domain=:d"),
        {"d": "upsert-uji.example"},
    ).scalar()
    s3.execute(text("DELETE FROM domain_cache WHERE domain=:d"), {"d": "upsert-uji.example"})
    s3.commit()
    s3.close()
    assert n == 1  # tidak ada duplikat
    assert row[0] == 42  # nilai terbaru menang


def test_domain_cache_concurrent_no_duplicate_key(pg_engine):
    """5 thread menulis domain yang sama bersamaan -> tidak ada error duplicate key."""
    domain = "race-uji.example"
    errors: list[str] = []

    def worker(i: int) -> None:
        S = sessionmaker(bind=pg_engine)
        s = S()
        try:
            _cache_put(s, domain, i, {"valid": True})
        except Exception as exc:  # noqa: BLE001
            errors.append(repr(exc))
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(worker, range(5)))

    S = sessionmaker(bind=pg_engine)
    check = S()
    n = check.execute(
        text("SELECT count(*) FROM domain_cache WHERE domain=:d"), {"d": domain}
    ).scalar()
    check.execute(text("DELETE FROM domain_cache WHERE domain=:d"), {"d": domain})
    check.commit()
    check.close()

    assert errors == []  # tidak ada satupun duplicate key / error
    assert n == 1  # tepat satu baris


def test_tabel_dan_kolom_terbentuk(pg_engine):
    """DDL nyata: 4 tabel domain + kolom target_url + CHECK extracted_urls."""
    with pg_engine.connect() as conn:
        tables = {
            r[0]
            for r in conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
            )
        }
        assert {"scans", "indicators", "extracted_urls", "domain_cache"} <= tables

        cols = {
            r[0]
            for r in conn.execute(
                text("SELECT column_name FROM information_schema.columns WHERE table_name='scans'")
            )
        }
        assert "target_url" in cols

        checks = {
            r[0]
            for r in conn.execute(
                text("SELECT conname FROM pg_constraint WHERE conname='ck_extracted_verdict'")
            )
        }
        assert "ck_extracted_verdict" in checks
