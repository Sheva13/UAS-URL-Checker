# 04 — API Specification

Base URL: `http://localhost:8000/api/v1`. Format: JSON (kecuali upload `.eml` = `multipart/form-data`). Tanpa autentikasi (MVP). CORS hanya untuk `CORS_ORIGINS`.

## 1. Endpoint

| Method | Path | Fungsi | Status sukses |
|---|---|---|---|
| GET | `/health` | Status komponen | 200 |
| POST | `/analyze/url` | Analisis URL | 200 |
| POST | `/analyze/email` | Analisis file `.eml` | 200 |
| POST | `/analyze/message` | Analisis teks pesan | 200 |
| GET | `/scans` | Daftar riwayat | 200 |
| GET | `/scans/{id}` | Detail scan | 200 |
| DELETE | `/scans/{id}` | Hapus scan | 204 |
| GET | `/scans/{id}/export` | Ekspor (`?format=json`; `pdf` = Could) | 200 |
| GET | `/stats` | Ringkasan jumlah per verdict/tipe | 200 |
| GET | `/model/info` | Versi & metrik model, status LLM | 200 |
| POST | `/scans/{id}/feedback` | (Could) tandai FP/FN | 201 |

## 2. Skema umum

### ScanResult

```json
{
  "id": "b7f1c2e4-5a1d-4f6e-9d3a-0c1e2f3a4b5c",
  "type": "url",
  "created_at": "2026-11-15T09:00:00Z",
  "input_preview": "http://bca-verifikasi.example/login",
  "target_url": "http://bca-verifikasi.example/login",
  "verdict": "phishing",
  "risk_score": 87,
  "scores": { "rule": 78, "ml": 92, "intel": 60, "llm_adjust": 3 },
  "indicators": [
    {
      "id": "URL_TYPOSQUAT",
      "category": "url",
      "severity": "high",
      "weight": 30,
      "title": "Domain meniru brand terkenal",
      "description": "Label domain 'bca-verifikasi' mirip brand 'bca'.",
      "evidence": "bca-verifikasi"
    }
  ],
  "ml": { "available": true, "model_version": "url-rf-2026-11-15", "probability": 0.92 },
  "extracted_urls": [
    { "url": "http://bca-verifikasi.example/login", "risk_score": 87, "verdict": "phishing" }
  ],
  "llm": {
    "enabled": true,
    "provider": "gemini",
    "scam_type": "impersonasi_bank",
    "explanation": "Tautan ini meniru situs bank ...",
    "recommendations": ["Jangan klik tautan", "Laporkan ke bank melalui kanal resmi"],
    "error": null
  },
  "recommendations": [
    "Jangan membuka tautan ini.",
    "Jangan memasukkan data login atau OTP.",
    "Laporkan ke pihak terkait melalui kanal resmi."
  ],
  "duration_ms": 1840
}
```

Catatan:
- `verdict` ∈ `safe | suspicious | phishing`.
- `severity` ∈ `info | low | medium | high | critical`.
- `type` ∈ `url | email | message`.
- `target_url` (opsional) hanya terisi untuk `type=url`: URL utuh tanpa masking (objek analisis). Untuk email/pesan bernilai `null`.
- `recommendations` (default, dihasilkan rule) **selalu ada**; `llm.recommendations` hanya jika LLM aktif.
- `llm` selalu ada; saat nonaktif: `{"enabled": false, "provider": "none", ...null}`.
- `ml.available` = model yang relevan untuk scan ini benar-benar dipakai; `model_version`/`probability` bernilai `null` bila model tidak tersedia. Untuk email, `model_version` mengikuti model teks bila teks ML dipakai, selain itu model URL.
- Untuk `type=email`, tambahan `email` (lihat bawah). Untuk `type=message`, `extracted_urls` boleh kosong.

### EmailDetails (hanya type=email)

```json
"email": {
  "from": "Layanan BCA <noreply@bca-verifikasi.example>",
  "from_domain": "bca-verifikasi.example",
  "reply_to_domain": "gmail.com",
  "return_path_domain": "mailer.example.net",
  "subject": "Akun Anda akan diblokir",
  "auth": { "spf": "fail", "dkim": "none", "dmarc": "fail" },
  "received_hops": 4,
  "links": [
    { "text": "bca.co.id", "href": "http://bca-verifikasi.example/login", "mismatch": true }
  ],
  "attachments": [
    { "filename": "form.html", "extension": ".html", "size": 2048, "sha256": "..." }
  ]
}
```

### Error

```json
{ "error": { "code": "validation_error", "message": "URL tidak valid.", "details": [] } }
```

Kode: `validation_error` (422), `file_too_large` (413), `unsupported_media_type` (415), `not_found` (404), `rate_limited` (429), `service_unavailable` (503), `internal_error` (500).

## 3. Detail endpoint

### POST `/analyze/url`

Request:
```json
{ "url": "http://bca-verifikasi.example/login", "use_llm": true }
```
- `url`: wajib, ≤ 2048 karakter; skema `http/https` (jika tanpa skema → ditambah `http://` untuk analisis).
- `use_llm`: opsional, default `true`; efektif hanya bila provider ≠ `none`.

Respons: `ScanResult` (type `url`).

### POST `/analyze/email`

`multipart/form-data`: `file` (`.eml`, ≤ `MAX_EML_BYTES`), `use_llm` (opsional).
Respons: `ScanResult` (type `email`, memuat `email` dan `extracted_urls`).

### POST `/analyze/message`

```json
{ "text": "Paket Anda tertahan. Bayar biaya di http://bit.ly/xxxx", "use_llm": true }
```
- `text`: wajib, 1–5000 karakter.
Respons: `ScanResult` (type `message`).

### GET `/scans`

Query: `limit` (1–100, default 20), `offset` (default 0), `type`, `verdict`, `q` (cari di `input_preview`).
```json
{ "total": 42, "items": [ { "id": "...", "type": "url", "verdict": "safe", "risk_score": 8, "input_preview": "...", "created_at": "..." } ] }
```

### GET `/scans/{id}` → `ScanResult` penuh. `DELETE` → 204.

### GET `/scans/{id}/export?format=json`

Mengembalikan `ScanResult` sebagai unduhan (`Content-Disposition: attachment; filename=phishlens-<id>.json`).

### GET `/stats`

```json
{ "total": 42, "by_verdict": { "safe": 20, "suspicious": 12, "phishing": 10 }, "by_type": { "url": 25, "email": 7, "message": 10 } }
```

### GET `/model/info`

```json
{
  "url_model": {
    "version": "url-rf-2026-11-27",
    "trained_on": "2026-11-27",
    "dataset": { "source": "OpenPhish + Tranco", "n_train": 16000, "n_test": 4000 },
    "metrics": { "precision": 0.93, "recall": 0.91, "f1": 0.92, "roc_auc": 0.97 }
  },
  "text_model": {
    "version": "text-lr-2026-11-27",
    "trained_on": "2026-11-27",
    "dataset": { "source": "Nazario + SMS spam + sintetis ID", "n_train": 8000, "n_test": 2000 },
    "metrics": { "precision": 0.90, "recall": 0.88, "f1": 0.89, "roc_auc": 0.95 }
  },
  "llm": { "provider": "none", "model": "", "enabled": false },
  "blocklist": { "entries": 3, "updated_at": "2026-11-27T00:00:00Z" }
}
```
(Angka di atas contoh format, bukan hasil sebenarnya.)

Catatan:
- Selalu **200**, termasuk saat model belum tersedia.
- `url_model`/`text_model` bernilai `null` bila model tidak dimuat (belum dilatih, checksum salah, atau file rusak). Frontend menampilkan "Model belum tersedia".
- `version` dibaca dari `metrics.json`; `trained_on`, `dataset`, dan `metrics` boleh `null` bila `metrics.json` tidak lengkap.
- `metrics` berisi `precision`, `recall`, `f1`, `roc_auc` — angka aktual, bukan target.
- `llm.enabled=false` bila `LLM_PROVIDER=none`.
- `blocklist.updated_at=null` bila file blocklist tidak ada.

### GET `/health`

```json
{ "status": "ok", "components": { "db": "ok", "ml": "ok", "llm": "disabled", "blocklist": "ok" } }
```
`components.ml` ∈ `ok | partial | unavailable`:
- `ok`: model URL & teks keduanya dimuat;
- `partial`: hanya salah satu model tersedia;
- `unavailable`: tidak ada model yang dimuat.

`status` = `degraded` bila komponen non-kritis bermasalah (DB tak terjangkau → `db: "unknown"`, atau `ml` bukan `ok`). Endpoint tetap mengembalikan **200** (dipakai sebagai readiness, bukan liveness keras) agar aplikasi tetap bisa dipantau saat model ML belum siap.

## 4. Aturan kontrak

- Perubahan bentuk response **wajib** memperbarui dokumen ini dan `frontend/lib/types.ts` dalam commit yang sama.
- Field baru bersifat opsional/aditif agar klien lama tidak rusak.
- Semua timestamp UTC ISO-8601.
- Tidak pernah mengembalikan isi lampiran, API key, atau stack trace.
