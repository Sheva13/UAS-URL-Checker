# 02 — MVP Scope

Aturan: **Must** wajib selesai sebelum mengerjakan **Should**; **Should** sebelum **Could**. Item di luar tabel ini = *Out of scope*.

## 1. Must (inti, menentukan nilai)

| # | Item | Catatan |
|---|---|---|
| M1 | URL Analyzer: rule lexical + typosquat + (domain age, TLS) + blocklist lokal | Tanpa redirect-expand |
| M2 | Model ML URL (Random Forest) terlatih + artefak `url_model.pkl`/`text_model.pkl` | Fitur lexical dari string URL; teks memakai TF-IDF + LogReg |
| M3 | Email Analyzer: parse `.eml`, SPF/DKIM/DMARC, mismatch pengirim, link mismatch, lampiran berbahaya, ekstrak URL → M1 | Upload file saja |
| M4 | Message Analyzer: rule `MSG_*` + ML teks (TF-IDF + LogReg) | Bahasa Indonesia + Inggris |
| M5 | Risk scoring + verdict + daftar indikator | Rumus di `03_ARCHITECTURE.md` |
| M6 | PostgreSQL: simpan scan + indikator; riwayat; detail; hapus | |
| M7 | Frontend: halaman Analyzer (3 tab), Detail hasil, Riwayat, Metodologi | |
| M8 | Docker Compose (web, api, db) + `.env.example` | |
| M9 | Test: ≥ 8 skenario terdokumentasi, pytest otomatis | |
| M10 | README lengkap + screenshot asli + video demo | |

## 2. Should (nilai tambah)

| # | Item |
|---|---|
| S1 | LLM Explainer (provider abstraction: gemini/groq/anthropic/ollama/none) + masking PII |
| S2 | Uji prompt injection otomatis |
| S3 | Ekspor JSON dari halaman detail |
| S4 | Halaman statistik ringkas (jumlah scan per verdict) |
| S5 | Cache hasil WHOIS/TLS per domain (TTL 24 jam) |

## 3. Could (hanya bila waktu sisa)

| # | Item |
|---|---|
| C1 | Ekspor PDF |
| C2 | Feedback "hasil ini salah" (FP/FN) + tabel `feedback` |
| C3 | Batch URL (unggah `.txt`) |
| C4 | Redirect-chain expand (HEAD request, anti-SSRF, flag default off) |
| C5 | Dark mode |
| C6 | Pembaruan blocklist terjadwal otomatis |

## 4. Out of scope

- Autentikasi/multi-user, role, billing.
- Integrasi inbox langsung (IMAP/Gmail API).
- Membuka halaman target/headless browser/screenshot situs.
- Analisis lampiran mendalam (sandbox, eksekusi, unpack).
- Deteksi gambar/QR code (quishing).
- Aplikasi mobile.
- Training ulang dari UI.

## 5. Urutan implementasi (garis besar)

1. Skeleton repo + Docker Compose + health check.
2. Analyzer URL (rule) → test.
3. Dataset + training ML URL → integrasi.
4. Analyzer pesan → ML teks.
5. Analyzer email.
6. Scoring + DB + riwayat.
7. Frontend.
8. LLM (Should).
9. Pengujian, screenshot, README, video.

Rincian per task ada di `10_TASK_BACKLOG.md`.

## 6. Kriteria "MVP selesai"

- [ ] Tiga fitur menghasilkan verdict benar pada seluruh sampel di `09_TEST_PLAN.md`.
- [ ] Aplikasi berjalan penuh dengan `LLM_PROVIDER=none`.
- [ ] `docker compose up --build` dari repo bersih berhasil.
- [ ] Riwayat tersimpan dan bisa dibuka ulang.
- [ ] Metrik model tercatat di halaman Metodologi dan README.
- [ ] README 10 butir lengkap; repo Private; dosen sudah diundang.
