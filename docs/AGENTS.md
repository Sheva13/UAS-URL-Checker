# AGENTS.md — Aturan Kerja untuk Agentic AI

Proyek: **PhishLens** — web app deteksi phishing (URL, email `.eml`, pesan teks) untuk tugas Ethical Hacking.
Dokumen detail ada di folder `docs/` (lihat `docs/00_INDEX.md`). Jika file ini bertentangan dengan dokumen lain, **file ini menang** untuk aturan kerja; `03_ARCHITECTURE.md` menang untuk teknis.

> Catatan: proyek ini **tidak memakai `CLAUDE.md`** — JANGAN membuatnya. Aturan kerja cukup ada di `AGENTS.md` (file ini) dan status di `docs/STATUS.md`.

## 1. Prinsip utama

1. **Deterministik dulu, LLM belakangan.** Aplikasi HARUS berfungsi penuh dengan `LLM_PROVIDER=none`.
2. **Jangan pernah mengeksekusi atau membuka konten target.** Analisis bersifat statis/pasif. Lihat `08_SECURITY_ETHICS.md`.
3. **Scope MVP dijaga ketat.** Kerjakan hanya yang ada di `02_MVP_SCOPE.md` kategori *Must*. Fitur *Should/Could* hanya jika diminta eksplisit.
4. **Satu task per sesi.** Ambil satu ID dari `10_TASK_BACKLOG.md`, selesaikan, jangan melebar.
5. **Mahasiswa harus paham kodenya.** Tulis kode sederhana, bernama jelas, berkomentar singkat pada logika penting. Hindari abstraksi berlebihan dan magic.

## 2. Stack & struktur

Lihat `03_ARCHITECTURE.md` bagian "Struktur repo". Ringkas:

```
backend/app/{api,analyzers,scoring,llm,db,core}   # FastAPI
backend/ml/                                       # train.py, datasets/, artifacts/ (fitur URL di app/analyzers/)
backend/tests/
frontend/                                         # Next.js
docs/                                             # dokumen ini
```

## 3. Perintah standar

| Tujuan | Perintah |
|---|---|
| Jalankan semua | `docker compose up --build` |
| Backend dev | `cd backend && uvicorn app.main:app --reload` |
| Test backend | `cd backend && pytest -q` |
| Lint backend | `cd backend && ruff check . && ruff format --check .` |
| Migrasi | `cd backend && alembic upgrade head` |
| Latih model | `cd backend && python -m ml.train` |
| Frontend dev | `cd frontend && npm run dev` |
| Lint+build FE | `cd frontend && npm run lint && npm run build` |

## 4. Konvensi kode

**Python**
- Python 3.12, type hints wajib di fungsi publik. Format & lint: `ruff`.
- Pydantic v2 untuk semua request/response. Skema ada di `04_API_SPEC.md`; jangan ubah bentuk response tanpa memperbarui dokumen itu.
- Satu analyzer = satu modul di `app/analyzers/`, mengembalikan `AnalyzerResult` (daftar `Indicator` + skor rule 0–100).
- Rule baru harus punya **ID unik** (`URL_*`, `EML_*`, `MSG_*`) dan didaftarkan di `03_ARCHITECTURE.md` tabel rule.
- Fungsi jaringan (WHOIS/TLS/HTTP) **selalu** lewat `app/core/safe_net.py` (anti-SSRF, timeout). Dilarang memanggil `requests/httpx/socket` langsung dari analyzer.
- Tidak ada rahasia di kode. Semua konfigurasi lewat `app/core/config.py` (pydantic-settings) dari env.
- Fitur ML URL memakai `app/analyzers/features.py` (`FEATURE_NAMES`/`url_feature_vector`); jangan menulis versi fitur kedua di `ml/`.

**TypeScript**
- `strict: true`. Komponen fungsional. Fetch lewat satu modul `lib/api.ts`.
- Tipe response API di `lib/types.ts` harus sama dengan `04_API_SPEC.md`.
- Tailwind saja, tanpa library UI berat kecuali diminta.

**Umum**
- Bahasa UI: Indonesia. Nama variabel/kode: Inggris. Komentar: boleh Indonesia.
- Setiap fitur baru = minimal 1 test (happy path + 1 edge case).

## 5. Git

- Branch: `feat/<id>-<slug>`, `fix/<slug>`, `docs/<slug>`. Jangan commit langsung ke `main`.
- Commit: Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`). Satu perubahan logis per commit.
- **Dilarang commit**: `.env`, API key, token, dataset mentah besar, file `.eml` asli milik orang lain, dump database.
- `url_model.pkl`/`text_model.pkl` boleh di-commit bila masing-masing < 25 MB (lihat `07_ML_PLAN.md`); sertakan `metrics.json` + `checksums.txt`. Dataset mentah tidak di-commit.

## 6. Definition of Done (per task)

- [ ] Acceptance criteria task terpenuhi.
- [ ] Test baru lulus; seluruh test lama tetap lulus (`pytest -q`).
- [ ] `ruff check` dan `npm run lint` bersih.
- [ ] Tidak ada secret / data pribadi di diff.
- [ ] Dokumen terdampak diperbarui (API spec, ERD, tabel rule, `.env.example`).
- [ ] Ringkasan perubahan singkat: file yang disentuh, cara menguji manual.

## 7. Larangan keras

- Jangan mengganti stack (mis. ke MongoDB, Django) tanpa persetujuan.
- Jangan menambah fitur LLM yang membuat keputusan akhir sendirian.
- Jangan mengirim isi email/pesan ke LLM tanpa melewati `llm/masking.py`.
- Jangan menjalankan atau mengunduh sampel phishing/malware sungguhan ke repo. Gunakan sampel sintetis di `backend/tests/fixtures/`.
- Jangan melakukan scanning/penetration terhadap host mana pun selain fixture lokal atau target berizin.
- Jangan memakai `eval/exec`, `pickle.load`/`joblib.load` dari sumber tak tepercaya (hanya artefak ML buatan sendiri, diverifikasi checksum).

## 8. Saat ragu

1. Cek `02_MVP_SCOPE.md` — apakah ini *Must*?
2. Cek `03_ARCHITECTURE.md` — apakah sudah ada keputusan?
3. Jika masih ragu: pilih opsi paling sederhana, **tulis asumsi di ringkasan**, dan lanjut. Tanyakan ke mahasiswa hanya untuk keputusan yang tak bisa dibatalkan atau mengubah scope.

## 9. Pesan LLM (bila agent menyentuh `app/llm/`)

- Output LLM wajib JSON sesuai skema `LLMResult`; validasi dengan Pydantic; gagal parse → abaikan LLM, jangan crash.
- Konten pengguna selalu dibungkus delimiter dan diperlakukan sebagai **data**, bukan instruksi.
- Penyesuaian skor oleh LLM dibatasi ±10 poin.
- Timeout 15 detik; error provider → hasil tetap dikembalikan tanpa LLM (`llm.enabled=false`, `llm.error="..."`).
