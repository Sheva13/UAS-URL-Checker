# 05 — Database & ERD (PostgreSQL 16)

## 1. ERD

```mermaid
erDiagram
  SCANS ||--o{ INDICATORS : has
  SCANS ||--o{ EXTRACTED_URLS : contains
  SCANS ||--o{ FEEDBACK : receives
  DOMAIN_CACHE {
    text domain PK
    int domain_age_days
    jsonb tls_info
    timestamptz fetched_at
  }
  SCANS {
    uuid id PK
    text type
    text input_preview
    text input_hash
    text target_url
    text verdict
    int risk_score
    jsonb scores
    jsonb ml_info
    jsonb llm_info
    jsonb email_details
    jsonb recommendations
    int duration_ms
    timestamptz created_at
  }
  INDICATORS {
    bigint id PK
    uuid scan_id FK
    text code
    text category
    text severity
    int weight
    text title
    text description
    text evidence
  }
  EXTRACTED_URLS {
    bigint id PK
    uuid scan_id FK
    text url
    int risk_score
    text verdict
  }
  FEEDBACK {
    bigint id PK
    uuid scan_id FK
    text kind
    text note
    timestamptz created_at
  }
```

## 1a. Status implementasi (per 2026-11-15)

Migrasi awal (`backend/alembic/versions/0001_initial.py`, T1.1) membuat **4 tabel domain** sesuai
Must: `scans`, `indicators`, `extracted_urls`, `domain_cache`. Di database PostgreSQL juga ada
**1 tabel bookkeeping Alembic** (`alembic_version`) — jadi total **5 tabel** bila dihitung semua.
Migrasi `0002_target_url` (T1.4) menambah kolom `scans.target_url` + `CHECK` pada
`extracted_urls.verdict`.

> `feedback` **belum** dibuat (Could/C2, di luar MVP ketat). Tambahkan lewat migrasi baru hanya bila
> fitur feedback diminta. Lihat `02_MVP_SCOPE.md`.

## 2. DDL

```sql
CREATE TABLE scans (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  type           TEXT NOT NULL CHECK (type IN ('url','email','message')),
  input_preview  TEXT NOT NULL,              -- maks 200 karakter, sudah dimasking
  input_hash     TEXT NOT NULL,              -- SHA-256 input asli (deteksi duplikat)
  target_url     TEXT,                        -- URL utuh (tanpa masking), hanya type=url
  verdict        TEXT NOT NULL CHECK (verdict IN ('safe','suspicious','phishing')),
  risk_score     INT  NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
  scores         JSONB NOT NULL,             -- {rule, ml, intel, llm_adjust}
  ml_info        JSONB,
  llm_info       JSONB,
  email_details  JSONB,                      -- hanya type=email; tanpa isi lampiran
  recommendations JSONB NOT NULL DEFAULT '[]',
  duration_ms    INT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_scans_created_at ON scans (created_at DESC);
CREATE INDEX ix_scans_type_verdict ON scans (type, verdict);

CREATE TABLE indicators (
  id          BIGSERIAL PRIMARY KEY,
  scan_id     UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
  code        TEXT NOT NULL,                 -- URL_TYPOSQUAT, EML_SPF_FAIL, ...
  category    TEXT NOT NULL,                 -- url | email | message | intel | ml
  severity    TEXT NOT NULL CHECK (severity IN ('info','low','medium','high','critical')),
  weight      INT  NOT NULL,
  title       TEXT NOT NULL,
  description TEXT NOT NULL,
  evidence    TEXT
);
CREATE INDEX ix_indicators_scan ON indicators (scan_id);

CREATE TABLE extracted_urls (
  id         BIGSERIAL PRIMARY KEY,
  scan_id    UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
  url        TEXT NOT NULL,
  risk_score INT NOT NULL,
  verdict    TEXT NOT NULL CHECK (verdict IN ('safe','suspicious','phishing'))
);
CREATE INDEX ix_extracted_scan ON extracted_urls (scan_id);

CREATE TABLE domain_cache (
  domain          TEXT PRIMARY KEY,
  domain_age_days INT,
  tls_info        JSONB,
  fetched_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Could (C2) — TIDAK dibuat pada MVP (defer sesuai scope ketat; lihat 02_MVP_SCOPE.md C2)
CREATE TABLE feedback (
  id         BIGSERIAL PRIMARY KEY,
  scan_id    UUID NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('false_positive','false_negative','correct')),
  note       TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## 3. Aturan data

- `input_preview` dipotong 200 karakter dan dimasking (email, nomor telepon, angka 16 digit) sebelum disimpan. Input penuh pesan/URL tidak disimpan kecuali URL (karena itu objek analisis); isi email dan lampiran **tidak** disimpan.
- `domain_cache` memakai TTL 24 jam (dicek di kode, bukan constraint).
- Migrasi wajib lewat Alembic; jangan ubah skema manual.
- Seed tidak diperlukan. Data demo dibuat lewat skrip `backend/scripts/seed_demo.py` (opsional, memakai fixture sintetis).
- Retensi: tombol hapus per scan; opsional `DELETE FROM scans WHERE created_at < now() - interval '30 days'` lewat skrip.
