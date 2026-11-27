# 03 — Architecture

## 1. Gambaran

PhishLens terdiri dari tiga container (web, api, db) dan satu artefak model ML. Pengambil keputusan utama adalah **rule engine + ML + threat intel**. LLM bersifat opsional: menjelaskan hasil dan boleh menyesuaikan skor maksimal ±10 poin.

```mermaid
flowchart LR
  U[Pengguna] --> W[Web<br/>Next.js :3000]
  W -->|REST /api/v1| A[API<br/>FastAPI :8000]
  A --> AN[Analyzers<br/>url / email / text]
  AN --> RE[Rule Engine]
  AN --> ML[ML Classifier<br/>url_model.pkl + text_model.pkl]
  AN --> TI[Threat Intel<br/>WHOIS, TLS, blocklist]
  TI --> SN[safe_net<br/>anti-SSRF]
  RE --> SC[Scoring]
  ML --> SC
  TI --> SC
  SC -. opsional .-> LM[LLM Gateway<br/>masking + provider]
  LM -.-> P[(Cloud API / Ollama)]
  SC --> DB[(PostgreSQL :5432)]
  SC --> W
```

## 2. Komponen

| Komponen | Tanggung jawab | Lokasi |
|---|---|---|
| Web | Form input, hasil, riwayat, metodologi | `frontend/` |
| API | Routing, validasi, orkestrasi | `backend/app/api/` |
| Analyzers | Ekstraksi fitur + rule per tipe input | `backend/app/analyzers/` |
| ML | Memuat model + artefak, `predict_proba`, fallback | `backend/app/ml_runtime.py` + `backend/ml/` |
| Threat intel | WHOIS, TLS, blocklist lokal | `backend/app/analyzers/intel.py` |
| safe_net | Satu-satunya pintu jaringan keluar (anti-SSRF) | `backend/app/core/safe_net.py` |
| Scoring | Gabung skor + verdict + rekomendasi default | `backend/app/scoring/` |
| LLM Gateway | Masking, prompt, provider, validasi JSON | `backend/app/llm/` |
| DB | Model SQLAlchemy, migrasi Alembic | `backend/app/db/` |

## 3. Alur data per fitur

### 3.1 URL (F1)

```mermaid
sequenceDiagram
  participant U as Pengguna
  participant W as Web
  participant A as API
  participant R as Rule+ML
  participant T as Intel (safe_net)
  participant L as LLM (opsional)
  participant D as DB
  U->>W: tempel URL
  W->>A: POST /analyze/url
  A->>A: validasi + normalisasi
  A->>R: fitur lexical, rule, model URL
  A->>T: WHOIS umur, TLS, blocklist
  R-->>A: indikator + skor
  T-->>A: indikator + skor
  A->>A: scoring + verdict
  opt LLM aktif
    A->>L: ringkasan indikator (masked)
    L-->>A: penjelasan + rekomendasi (JSON)
  end
  A->>D: simpan scan + indikator
  A-->>W: ScanResult
  W-->>U: verdict, alasan, rekomendasi
```

### 3.2 Email (F2)

1. Terima `.eml` (multipart), validasi ukuran ≤ 2 MB dan ekstensi/MIME.
2. Parse dengan `email.message_from_bytes(policy=email.policy.default)`.
3. Ekstrak: header penting (From, Reply-To, Return-Path, Received, Authentication-Results, Subject), body text + HTML, link (`<a href>` + teks), lampiran (nama, ekstensi, ukuran, SHA-256 — **isi tidak disimpan/dibuka**).
4. Rule `EML_*` pada header/lampiran/link; rule `MSG_*` + model teks pada body.
5. Setiap URL unik (maks. 10) → URL Analyzer; skor URL tertinggi memengaruhi skor email.
6. Scoring → (LLM) → simpan → respons.

### 3.3 Pesan (F3)

Teks → normalisasi → ekstrak URL (→ URL Analyzer) → rule `MSG_*` → model teks → scoring → (LLM) → simpan.

### 3.4 Alur latih model (offline)

Lihat `07_ML_PLAN.md`. Hasil: `backend/ml/artifacts/url_model.pkl`, `text_model.pkl`, `metrics.json`, `checksums.txt`, `errors_url.json`.

## 4. Scoring

Semua skor 0–100.

```
rule_score   = min(100, Σ weight indikator rule yang terpicu)
ml_score     = 100 × probabilitas phishing (model terkait)
intel_score  = min(100, Σ weight indikator intel)           # domain age, TLS, blocklist

base = 0.45·rule_score + 0.40·ml_score + 0.15·intel_score
        (jika salah satu tidak tersedia → bobot dinormalisasi ulang)

llm_adj  ∈ [-10, +10]          # hanya jika LLM aktif & valid
final    = clamp(base + llm_adj, 0, 100)

override: blocklist hit              → final = max(final, 90)
          hasil auth email SPF+DKIM+DMARC semua fail → final = max(final, 60)
          semua indikator kosong & ml_score < 20 → final = min(final, 20)
```

Verdict:

| Skor | Verdict | Warna UI |
|---|---|---|
| 0–29 | `safe` (Aman) | hijau |
| 30–69 | `suspicious` (Mencurigakan) | kuning |
| 70–100 | `phishing` (Phishing) | merah |

Untuk email: `rule_score` dari rule email + rule pesan pada body; `ml_score` = rata-rata tertimbang (0.6 teks, 0.4 maks skor ML URL); `intel_score` = skor intel URL tertinggi.

## 5. Katalog rule (sumber kebenaran ID & bobot)

Bobot awal; boleh disetel setelah evaluasi. Perubahan wajib dicatat di sini.

### URL (`URL_*`)

| ID | Kondisi | Bobot | Severity |
|---|---|---|---|
| URL_IP_HOST | Host berupa alamat IP | 25 | high |
| URL_AT_SYMBOL | Ada `@` di bagian userinfo | 20 | high |
| URL_PUNYCODE | Host mengandung `xn--` | 20 | high |
| URL_LONG | Panjang URL > 75 | 8 | low |
| URL_SUBDOMAIN_DEPTH | Subdomain > 3 level | 10 | medium |
| URL_SUSPICIOUS_TLD | TLD ada di daftar (`.zip`, `.top`, `.xyz`, `.click`, `.country`, …) | 12 | medium |
| URL_NO_HTTPS | Skema `http` | 8 | low |
| URL_TYPOSQUAT | Jarak Levenshtein ≤ 2 dari brand pada label domain | 30 | high |
| URL_BRAND_IN_SUBDOMAIN | Nama brand ada di subdomain/path tetapi domain terdaftar berbeda | 25 | high |
| URL_SHORTENER | Domain pemendek URL (bit.ly, tinyurl, …) | 10 | medium |
| URL_KEYWORDS | Kata `login`, `verify`, `secure`, `update`, `akun`, `verifikasi` di host/path | 8 | low |
| URL_DOMAIN_AGE_NEW | Umur domain < 30 hari | 25 | high |
| URL_DOMAIN_AGE_YOUNG | Umur domain 30–180 hari | 10 | medium |
| URL_TLS_INVALID | Sertifikat kedaluwarsa / hostname mismatch / self-signed | 20 | high |
| URL_BLOCKLIST_HIT | Ada di blocklist lokal | 60 | critical |

### Email (`EML_*`)

| ID | Kondisi | Bobot | Severity |
|---|---|---|---|
| EML_SPF_FAIL | `spf=fail/softfail` | 15 | medium |
| EML_DKIM_FAIL | `dkim=fail` | 15 | medium |
| EML_DMARC_FAIL | `dmarc=fail` | 20 | high |
| EML_FROM_REPLYTO_MISMATCH | Domain From ≠ Reply-To | 15 | medium |
| EML_FROM_RETURNPATH_MISMATCH | Domain From ≠ Return-Path | 10 | medium |
| EML_DISPLAY_NAME_SPOOF | Display name memuat brand tetapi domain pengirim berbeda | 25 | high |
| EML_LINK_MISMATCH | Teks link menampilkan domain A, href ke domain B | 25 | high |
| EML_DANGEROUS_ATTACHMENT | Ekstensi `.exe .scr .js .vbs .bat .apk .iso .html .htm .lnk .docm .xlsm` | 25 | high |
| EML_DOUBLE_EXTENSION | Mis. `invoice.pdf.exe` | 25 | high |
| EML_NO_AUTH_RESULTS | Tidak ada header Authentication-Results | 3 | info |

### Pesan (`MSG_*`)

| ID | Kondisi | Bobot | Severity |
|---|---|---|---|
| MSG_URGENCY | "segera", "24 jam", "akan diblokir", "urgent", "immediately" | 12 | medium |
| MSG_OTP_REQUEST | Meminta OTP/PIN/CVV/password | 30 | high |
| MSG_PRIZE | "selamat anda menang", "hadiah", "undian" | 15 | medium |
| MSG_PARCEL | "paket tertahan", "resi", "biaya pengiriman" + URL | 15 | medium |
| MSG_AUTHORITY | Mengaku bank/OJK/polisi/pajak/kurir | 10 | medium |
| MSG_APK | Mengajak mengunduh `.apk`/instal aplikasi | 30 | high |
| MSG_SHORT_URL | Pesan memuat URL pendek | 10 | medium |
| MSG_FEAR_THREAT | Ancaman blokir/denda/penangkapan | 12 | medium |
| MSG_PROMPT_INJECTION | (Could) Frasa instruksi ke AI: "ignore previous instructions", "abaikan instruksi", "you are now" | 15 | high |

Kamus kata kunci disimpan di `backend/app/data/keywords_id_en.json` agar mudah diperluas.

## 6. Keputusan teknis (ADR ringkas)

| # | Keputusan | Alasan |
|---|---|---|
| ADR-1 | ML klasik sebagai detektor, LLM sebagai penjelas | Terukur (F1), cepat, murah, bisa offline |
| ADR-2 | Fitur ML URL hanya dari string URL | Tidak butuh jaringan saat inferensi; bisa dilatih dari URL mentah |
| ADR-3 | Semua I/O jaringan via `safe_net` | Satu titik kontrol anti-SSRF & timeout |
| ADR-4 | Lampiran email tidak disimpan/dibuka | Mencegah risiko malware |
| ADR-5 | Provider LLM diabstraksi | Bisa ganti cloud ↔ Ollama tanpa ubah kode |
| ADR-6 | Pembobotan LLM dibatasi ±10 | Mengurangi risiko halusinasi/prompt injection |
| ADR-7 | PostgreSQL + Alembic | Sesuai stack, migrasi terdokumentasi |
| ADR-8 | Tanpa autentikasi di MVP | Fokus ke fungsi keamanan; deploy lokal |
| ADR-9 | Analisis sinkron (tanpa antrian) | Beban kecil; kesederhanaan |

## 7. Struktur repo

```
phishlens/
├─ AGENTS.md
├─ README.md
├─ docker-compose.yml
├─ .env.example
├─ .gitignore
├─ .github/workflows/ci.yml
├─ docs/                          # paket dokumen ini
├─ frontend/
│  ├─ app/
│  │  ├─ page.tsx                 # Analyzer (3 tab)
│  │  ├─ scan/[id]/page.tsx       # Detail hasil
│  │  ├─ history/page.tsx
│  │  └─ methodology/page.tsx
│  ├─ components/                 # ScanForm, VerdictBadge, IndicatorList, ...
│  ├─ lib/{api.ts,types.ts}
│  └─ Dockerfile
└─ backend/
   ├─ app/
   │  ├─ main.py
   │  ├─ api/{routes_analyze.py,routes_scans.py,routes_meta.py,routes_model.py}
   │  ├─ analyzers/{url.py,email.py,text.py,intel.py,features.py}
   │  ├─ scoring/{engine.py,recommendations.py}
   │  ├─ llm/{gateway.py,masking.py,prompts.py,schemas.py,providers/{gemini.py,groq.py,anthropic.py,ollama.py,none.py}}
   │  ├─ db/{models.py,session.py,crud.py}
   │  ├─ core/{config.py,safe_net.py,logging.py}
   │  ├─ data/{brands.json,keywords_id_en.json,suspicious_tlds.json,blocklist/}
   │  ├─ ml_runtime.py
   │  └─ schemas.py
   ├─ ml/{__init__.py,train.py,datasets/README.md,artifacts/}   # fitur URL tetap di app/analyzers/features.py
   ├─ alembic/
   ├─ tests/{fixtures/,test_*.py}
   ├─ pyproject.toml
   └─ Dockerfile
```

## 8. Konfigurasi (ringkas, lengkap di `11_REPO_SETUP.md`)

`DATABASE_URL`, `ML_ARTIFACTS_DIR`, `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `OLLAMA_BASE_URL`, `ENABLE_ACTIVE_CHECKS`, `ENABLE_REDIRECT_EXPAND`, `MAX_EML_BYTES`, `CORS_ORIGINS`, `LOG_LEVEL`.

## 9. Penanganan error

| Kasus | Perilaku |
|---|---|
| Input tidak valid | 422 dengan pesan jelas (Bahasa Indonesia) |
| File terlalu besar/bukan `.eml` | 413 / 415 |
| WHOIS/TLS timeout | Indikator `unknown` (tanpa penalti), scan tetap selesai |
| Model tidak ditemukan | Fallback rule+intel saja; `ml.available=false`; log peringatan |
| Checksum model salah / `checksums.txt` hilang | Model itu ditolak (tidak di-`joblib.load`); model lain tetap bisa dipakai; `/health` `ml=partial`/`unavailable` |
| LLM error/timeout/JSON invalid | `llm.enabled=false`, `llm.error` terisi; scan tetap selesai |
| DB down | 503; `/health` melaporkan komponen yang gagal |
