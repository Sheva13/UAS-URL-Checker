"""Rate limit in-memory sederhana (T4.6) — cukup untuk 1 worker (lihat catatan).

Keterbatasan yang disadari: bila API dijalankan dengan >1 worker, hitungan per
worker tidak sinkron. Untuk tugas ini cukup **1 worker**. Slot dibersihkan
berdasarkan jendela waktu, jadi memori tidak tumbuh tanpa batas.
"""

import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.errors import RateLimitedError

_WINDOW_SECONDS = 60
_hits: dict[str, deque] = defaultdict(deque)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> None:
    """Dependency FastAPI: batasi jumlah request per IP per menit."""
    limit = settings.rate_limit_per_minute
    if limit <= 0:
        return
    key = _client_key(request)
    now = time.monotonic()
    bucket = _hits[key]
    while bucket and now - bucket[0] > _WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= limit:
        raise RateLimitedError("Terlalu banyak permintaan; coba lagi sebentar lagi.")
    bucket.append(now)


def reset_rate_limit() -> None:
    """Kosongkan penghitung (dipakai test agar tidak saling memengaruhi)."""
    _hits.clear()
