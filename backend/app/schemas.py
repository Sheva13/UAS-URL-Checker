"""Skema Pydantic (API) — sumber kontrak `04_API_SPEC.md` (T1.2).

Semua model respons memakai `snake_case` sesuai spesifikasi. Untuk field yang
bertabrakan dengan kata kunci Python (mis. ``from``) dipakai alias.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Verdict = Literal["safe", "suspicious", "phishing"]
ScanType = Literal["url", "email", "message"]
Severity = Literal["info", "low", "medium", "high", "critical"]


class IndicatorOut(BaseModel):
    """Satu indikator pada hasil scan (field `id` = kode rule)."""

    id: str
    category: str
    severity: Severity
    weight: int
    title: str
    description: str
    evidence: str | None = None


class Scores(BaseModel):
    """Komponen skor. `ml`/`intel` null bila komponen tidak tersedia."""

    rule: float = 0
    ml: float | None = None
    intel: float | None = None
    llm_adjust: float = 0


class MlInfo(BaseModel):
    """Info model ML. Saat tidak ada model: `available=false`."""

    available: bool = False
    model_version: str | None = None
    probability: float | None = None


class LlmInfo(BaseModel):
    """Info LLM. Saat nonaktif: `{"enabled": false, "provider": "none", ...}`."""

    enabled: bool = False
    provider: str = "none"
    scam_type: str | None = None
    explanation: str | None = None
    recommendations: list[str] = Field(default_factory=list)
    error: str | None = None


class ExtractedUrlOut(BaseModel):
    """URL yang diekstrak dari email/pesan + hasil analisisnya."""

    url: str
    risk_score: int
    verdict: Verdict


class EmailLink(BaseModel):
    """Link di body email. `mismatch=true` bila teks menampilkan domain berbeda dari href."""

    text: str | None = None
    href: str
    mismatch: bool = False


class EmailAttachment(BaseModel):
    """Metadata lampiran — isi lampiran TIDAK pernah disimpan/dibuka."""

    filename: str
    extension: str
    size: int
    sha256: str


class EmailAuth(BaseModel):
    """Hasil autentikasi email dari header Authentication-Results."""

    spf: str = "none"
    dkim: str = "none"
    dmarc: str = "none"


class EmailDetails(BaseModel):
    """Detail khusus `type=email`. `from` dipetakan dari alias."""

    model_config = ConfigDict(populate_by_name=True)

    from_: str | None = Field(default=None, alias="from", serialization_alias="from")
    from_domain: str | None = None
    reply_to_domain: str | None = None
    return_path_domain: str | None = None
    subject: str | None = None
    auth: EmailAuth = Field(default_factory=EmailAuth)
    received_hops: int = 0
    links: list[EmailLink] = Field(default_factory=list)
    attachments: list[EmailAttachment] = Field(default_factory=list)


class ScanResult(BaseModel):
    """Hasil analisis lengkap (lihat 04_API_SPEC.md §2)."""

    id: UUID
    type: ScanType
    created_at: datetime
    input_preview: str
    target_url: str | None = None
    verdict: Verdict
    risk_score: int
    scores: Scores
    indicators: list[IndicatorOut] = Field(default_factory=list)
    ml: MlInfo = Field(default_factory=MlInfo)
    extracted_urls: list[ExtractedUrlOut] = Field(default_factory=list)
    llm: LlmInfo = Field(default_factory=LlmInfo)
    recommendations: list[str] = Field(default_factory=list)
    email: EmailDetails | None = None
    duration_ms: int | None = None


class ScanListItem(BaseModel):
    """Item ringkas untuk daftar riwayat GET /scans."""

    id: UUID
    type: ScanType
    verdict: Verdict
    risk_score: int
    input_preview: str
    created_at: datetime


class ScanListResponse(BaseModel):
    """Respons GET /scans (total + halaman item)."""

    total: int
    items: list[ScanListItem]


class StatsResponse(BaseModel):
    """Respons GET /stats."""

    total: int
    by_verdict: dict[str, int]
    by_type: dict[str, int]


# ---------- Request bodies ----------


class AnalyzeUrlRequest(BaseModel):
    """Body POST /analyze/url."""

    url: str = Field(min_length=1, max_length=2048)
    use_llm: bool = True


class AnalyzeMessageRequest(BaseModel):
    """Body POST /analyze/message."""

    text: str = Field(min_length=1, max_length=5000)
    use_llm: bool = True


# ---------- Error ----------


class ErrorBody(BaseModel):
    """Isi `error` pada respons gagal (04_API_SPEC.md §2)."""

    code: str
    message: str
    details: list = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Bungkus error standar."""

    error: ErrorBody
