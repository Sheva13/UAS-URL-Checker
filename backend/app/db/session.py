"""Engine & session SQLAlchemy.

Engine dibuat lazy (tidak connect sampai dipakai). `get_db` adalah dependency
FastAPI untuk menyediakan sesi per-request (dipakai pada T1.4).
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

engine = create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Dependency FastAPI: buka sesi DB, tutup setelah request selesai."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
