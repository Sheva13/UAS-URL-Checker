# 10 — Task Backlog & User Stories

Format: `ID · judul · estimasi (S=≤2 jam, M=½–1 hari, L=1–2 hari) · prioritas`. Setiap task punya acceptance criteria (AC). Kerjakan berurutan per fase; satu task per sesi agent. Estimasi bersifat kasar.

Legenda: **Must / Should / Could** (lihat `02_MVP_SCOPE.md`).

> **Status pengerjaan aktual** (task mana yang sudah selesai) ada di **[`STATUS.md`](STATUS.md)** — perbarui file itu setiap akhir sesi. Dokumen ini = *rencana*; `STATUS.md` = *kemajuan*.

## Fase 0 — Fondasi

| ID | Task | Est | Pri |
|---|---|---|---|
| T0.1 | Buat repo Private, struktur folder, `.gitignore`, `docs/`, `AGENTS.md` | S | Must |
| T0.2 | Skeleton FastAPI + `/health` + config pydantic-settings | S | Must |
| T0.3 | Skeleton Next.js + Tailwind + halaman kosong 4 route | S | Must |
| T0.4 | Docker Compose (web, api, db) + `.env.example` | M | Must |
| T0.5 | CI GitHub Actions (ruff, pytest, lint+build FE) | S | Should |

**AC T0.2:** `GET /api/v1/health` → 200 `{"status":"ok", ...}`; app membaca `DATABASE_URL`.
**AC T0.4:** `docker compose up --build` dari repo bersih → web :3000 dan api :8000 hidup; db sehat.

## Fase 1 — Database & kerangka analisis

| ID | Task | Est | Pri |
|---|---|---|---|
| T1.1 | Model SQLAlchemy + migrasi Alembic sesuai `05_DATABASE_ERD.md` | M | Must |
| T1.2 | Skema Pydantic `ScanResult`, `Indicator`, dll sesuai `04_API_SPEC.md` | S | Must |
| T1.3 | Modul scoring (`scoring/engine.py`) + verdict + rekomendasi default | M | Must |
| T1.4 | CRUD scans + endpoint `/scans`, `/scans/{id}`, DELETE, `/stats` | M | Must |

**AC T1.3:** unit test rumus (normalisasi bobot, override blocklist, ambang 30/70) lulus.
**AC T1.4:** filter `type`/`verdict`, paginasi `limit/offset`, hapus → 204 dan cascade indikator.

## Fase 2 — `safe_net` & URL Analyzer (F1)

| ID | Task | Est | Pri |
|---|---|---|---|
| T2.1 | `core/safe_net.py` + test SSRF (T-09) | M | Must |
| T2.2 | `analyzers/features.py`: normalisasi URL + fitur lexical | M | Must |
| T2.3 | Rule `URL_*` lexical (tanpa jaringan) + data `brands.json`, `suspicious_tlds.json` | M | Must |
| T2.4 | Intel: WHOIS umur domain, TLS check via `safe_net`, cache `domain_cache` | M | Must |
| T2.5 | Blocklist lokal (loader + skrip unduh feed) | M | Must |
| T2.6 | Endpoint `POST /analyze/url` + simpan ke DB | M | Must |

**AC T2.1:** URL ke loopback/private/metadata/`localhost`/port non-80-443 ditolak; resolver di-mock; tidak ada socket keluar.
**AC T2.3:** tiap rule punya test positif+negatif; ID cocok dengan katalog di `03_ARCHITECTURE.md`.
**AC T2.4:** timeout 4 s; kegagalan → indikator unknown tanpa penalti; scan tetap selesai.
**AC T2.6:** T-01, T-02, T-03 memberi verdict sesuai (tanpa ML dulu).

## Fase 3 — ML

| ID | Task | Est | Pri |
|---|---|---|---|
| T3.1 | Unduh/susun dataset URL + `datasets/README.md` | M | Must |
| T3.2 | Verifikasi `app/analyzers/features.py` + `FEATURE_NAMES`/`url_feature_vector` + test konsistensi | M | Must |
| T3.3 | `ml/train.py` URL model: group split, CV, metrik, `metrics.json`, `checksums.txt`, `errors_url.json` | L | Must |
| T3.4 | `ml_runtime.py` (checksum, versi nyata, fallback per model) + integrasi scoring | M | Must |
| T3.5 | Dataset teks (Inggris + 150–300 sintetis Indonesia) | M | Must |
| T3.6 | Latih text model + integrasi | M | Must |
| T3.7 | Endpoint `/model/info` + halaman Metodologi memakai datanya | S | Must |

**AC T3.2:** `FEATURE_NAMES`/`url_feature_vector` memakai `extract_url_features` yang sama untuk training & inferensi; test memastikan tidak ada fitur string (`registered_domain`) yang masuk vektor.
**AC T3.3:** menjalankan `python -m ml.train` dari folder `backend/` menghasilkan artefak + metrik; `.pkl` < 25 MB per file; seed tetap.
**AC T3.4:** tanpa file model → `ml.available=false`, scan tetap jalan; checksum salah → model ditolak; model parsial → `/health` `ml=partial`.
**AC T3.7:** `GET /model/info` selalu 200; model belum ada → `url_model`/`text_model` bernilai `null`; `blocklist.entries`/`updated_at` terisi.

## Fase 4 — Pesan & Email (F3, F2)

| ID | Task | Est | Pri |
|---|---|---|---|
| T4.1 | Rule `MSG_*` + `keywords_id_en.json` + test | M | Must |
| T4.2 | `POST /analyze/message` (rule + ML teks + URL ekstraksi → URL analyzer) | M | Must |
| T4.3 | Parser `.eml` (header, auth, link, lampiran hash) | L | Must |
| T4.4 | Rule `EML_*` + test dengan fixture | M | Must |
| T4.5 | `POST /analyze/email` (upload, batas ukuran/MIME, ekstraksi URL maks 10) | M | Must |
| T4.6 | Rate limit + batas ukuran global | S | Must |

**AC T4.3:** `phish_spf_fail.eml` → spf=fail, dmarc=fail, reply-to mismatch, link mismatch, lampiran `.html` terdeteksi; lampiran **tidak** disimpan.
**AC T4.5:** 3 MB → 413; bukan `.eml` → 415; hasil memuat `email` dan `extracted_urls`.

## Fase 5 — Frontend

| ID | Task | Est | Pri |
|---|---|---|---|
| T5.1 | `lib/api.ts`, `lib/types.ts` sesuai API spec | S | Must |
| T5.2 | Halaman Analyzer (tab URL/Email/Pesan) + loading/error state | M | Must |
| T5.3 | Komponen hasil: VerdictBadge, ScoreBar, IndicatorList, ScoreBreakdown | M | Must |
| T5.4 | Halaman Detail `/scan/[id]` + EmailDetailsCard + ExtractedUrlList | M | Must |
| T5.5 | Halaman Riwayat (filter, paginasi, hapus) | M | Must |
| T5.6 | Halaman Metodologi | S | Must |
| T5.7 | Ekspor JSON | S | Should |
| T5.8 | Responsif + polish aksesibilitas | S | Should |

**AC T5.2:** ketiga tab mengirim ke endpoint benar; error validasi ditampilkan tanpa menghapus input.
**AC T5.3:** warna + ikon + teks verdict.

## Fase 6 — LLM (Should)

| ID | Task | Est | Pri |
|---|---|---|---|
| T6.1 | `llm/schemas.py`, `masking.py`, `prompts.py` + test masking | M | Should |
| T6.2 | Provider interface + `none` + satu provider cloud + `ollama` | M | Should |
| T6.3 | Gateway: timeout 15 s, validasi JSON, clamp ±10, fallback | M | Should |
| T6.4 | Integrasi ke scoring + UI `LlmCard` | S | Should |
| T6.5 | Test prompt injection (T-08) dengan provider palsu | M | Should |
| T6.6 | `MSG_PROMPT_INJECTION` rule | S | Could |

**AC T6.3:** JSON invalid/timeout/error → `llm.enabled=false`, status 200.
**AC T6.5:** verdict tidak turun ke `safe` akibat instruksi injeksi.

## Fase 7 — Finishing

| ID | Task | Est | Pri |
|---|---|---|---|
| T7.1 | Jalankan seluruh skenario uji; isi tabel aktual + bukti | M | Must |
| T7.2 | Screenshot asli sesuai `06_UIUX_WIREFRAME.md` §6 | S | Must |
| T7.3 | Lengkapi README (10 butir) dari template `11_REPO_SETUP.md` | M | Must |
| T7.4 | Hardening checklist `08_SECURITY_ETHICS.md` §6 | M | Must |
| T7.5 | Rekam & unggah video YouTube 3–5 menit (Unlisted/Public) | M | Must |
| T7.6 | Undang dosen, cek akses, isi format Google Classroom | S | Must |
| T7.7 | Latihan penjelasan arsitektur & modifikasi kecil (untuk poin pemahaman) | M | Must |

## Could / nilai tambah (jika waktu sisa)

| ID | Task |
|---|---|
| TC.1 | Ekspor PDF |
| TC.2 | Feedback FP/FN + tabel `feedback` |
| TC.3 | Batch URL |
| TC.4 | Redirect-chain expand (anti-SSRF per hop) |
| TC.5 | Dark mode |
| TC.6 | Pembaruan blocklist terjadwal |
| TC.7 | Pre-commit gitleaks |

## Pemetaan user story → task

| Story (PRD) | Task |
|---|---|
| US-1 URL | T2.1–T2.6, T3.2–T3.4, T5.2–T5.3 |
| US-2 Email | T4.3–T4.5, T5.4 |
| US-3 Pesan | T4.1–T4.2, T3.5–T3.6 |
| US-4 Riwayat | T1.1, T1.4, T5.5 |
| US-5 Ekspor | T5.7 (TC.1) |
| US-6 Jalankan sekali perintah | T0.4, T7.3 |
| US-7 Penjelasan AI | T6.1–T6.4 |

## Urutan kerja kritis

`T0.x → T1.x → T2.1/T2.2/T2.3 → T2.6 → T3.x → T4.x → T5.x → T6.x → T7.x`.
Jika waktu mepet: potong Fase 6 dan item Could; **jangan** memotong pengujian (T7.1) dan dokumentasi (T7.3).

## Pembagian untuk 2–3 orang (opsional)

| Orang | Fokus |
|---|---|
| A | Backend analyzer + safe_net + scoring + test |
| B | ML (dataset, training, evaluasi) + LLM gateway |
| C | Frontend + Docker + README + video |

Semua anggota wajib memahami seluruh alur (poin rubrik 5%).
