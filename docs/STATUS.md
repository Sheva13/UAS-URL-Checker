# Papan Progres (Status Proyek)

> **File ini = sumber kebenaran "sampai mana kita".** Perbarui di **akhir setiap sesi kerja**:
> ubah status task yang berubah, dan perbarui baris "Terakhir diperbarui" (tanggal + commit).
> Rencana lengkap + acceptance criteria tiap task ada di [`10_TASK_BACKLOG.md`](10_TASK_BACKLOG.md).

**Terakhir diperbarui:** 2026-11-28 · commit terakhir `0ac52fc` · branch `main` (perubahan frontend belum di-commit)

## Legenda

**Status:**

| Ikon | Arti |
|---|---|
| ✅ | Selesai — sudah di-commit, test & lint hijau |
| 🔄 | Sedang dikerjakan / task berikutnya |
| ⬜ | Belum dikerjakan |
| ⏭️ | Ditunda / opsional (Should/Could) |

**Pemilik (owner):**

| Kode | Orang | Peran |
|---|---|---|
| **A** | Sheva | Backend core (DB/skema/scoring/CRUD) + Analyzer URL/Email/Pesan + Keamanan |
| **B** | Anggota B *(ganti nama)* | ML (URL + teks) + LLM (Should) |
| **C** | Anggota C *(ganti nama)* | Frontend + aset demo (screenshot/video) + README |

## Ringkasan per fase

| Fase | Cakupan | Area | Owner | Status | Catatan |
|---|---|---|---|---|---|
| 0 — Fondasi | T0.1–T0.5 | Infra/repo | A | ✅ Selesai | CI (T0.5) termasuk. ⚠️ Repo masih **PUBLIK** → wajib di-Private-kan (`11_REPO_SETUP.md §1`). |
| 1 — Database & kerangka analisis | T1.1–T1.4 | **Backend** | A | ✅ Selesai | T1.1–T1.4 ✅ (model + migrasi, skema Pydantic, scoring, CRUD/riwayat). |
| 2 — `safe_net` & URL Analyzer | T2.1–T2.6 | **Backend** | A | ✅ Selesai | safe_net anti-SSRF, fitur+rule `URL_*`, intel (WHOIS/TLS/cache), blocklist, `POST /analyze/url`. |
| 3 — ML | T3.1–T3.7 | **ML (backend)** | B | 🔄 Sebagian | Infrastruktur runtime + `/model/info` + vektor fitur ✅; dataset & training (T3.1/T3.3/T3.5/T3.6) dikerjakan B berikutnya. |
| 4 — Pesan & Email | T4.1–T4.6 | **Backend** | A | ✅ Selesai | Rule `MSG_*`/`EML_*`, parser `.eml`, `/analyze/message` & `/analyze/email`, rate-limit + batas ukuran. |
| 5 — Frontend | T5.1–T5.8 | **Frontend** | C | ⬜ | Bisa mulai dari `04_API_SPEC.md` + mock, tanpa menunggu backend. |
| 6 — LLM (Should) | T6.1–T6.6 | **ML/backend** | B | ⏭️ | Opsional, dipotong bila waktu mepet. |
| 7 — Finishing | T7.1–T7.7 | Lintas | A/B/C | 🔄 Sebagian | T7.4 hardening backend sebagian ✅ (lihat `08_SECURITY_ETHICS.md §6`). |

**Progres task Must: 27 dari 40** — Fase 0–2 & 4 (seluruh porsi backend/Sheva) selesai, ditambah T3.2 & T3.4 (infrastruktur ML), **T5.1–T5.5 (frontend)**, dan **T0.5 (Should)**.
Sisa: T3.1/T3.3/T3.5/T3.6 (dataset & training, B), T5.6 bagian metrik model (C, ditunda sampai ML siap), dan sebagian Fase 7 (finishing bersama).

## Papan task detail

### Fase 0 — Fondasi
| ID | Task | Pri | Owner | Status | Bukti / commit |
|---|---|---|---|---|---|
| T0.1 | Struktur repo, `.gitignore`, `docs/`, `AGENTS.md` | Must | A | ✅ | `8303e35` · ⚠️ repo masih PUBLIK |
| T0.2 | Skeleton FastAPI + `/health` + config pydantic-settings | Must | A | ✅ | `19e62de` |
| T0.3 | Skeleton Next.js + Tailwind + 4 route kosong | Must | A | ✅ | `84f9ab2` |
| T0.4 | Docker Compose (db/api/web) + `.env.example` | Must | A | ✅ | `f8ad7fd` |
| T0.5 | CI GitHub Actions (ruff+pytest, lint+build FE) | Should | A | ✅ | `63df8cd` |

### Fase 1 — Database & kerangka analisis
| ID | Task | Pri | Owner | Status | Bukti / commit |
|---|---|---|---|---|---|
| T1.1 | Model SQLAlchemy + migrasi Alembic | Must | A | ✅ | `a9e9abb` · 4 tabel + `alembic_version`; `alembic check` bersih |
| T1.2 | Skema Pydantic `ScanResult`, `Indicator`, dll (`04_API_SPEC.md`) | Must | A | ✅ | Pydantic v2 (alias `from_`, default aman); test `test_schemas` |
| T1.3 | Modul scoring (`scoring/engine.py`) + verdict + rekomendasi | Must | A | ✅ | Rumus `03_ARCHITECTURE.md §4` (bobot .45/.40/.15, override); test scoring |
| T1.4 | CRUD `/scans`, `/scans/{id}`, DELETE, `/stats` | Must | A | ✅ | `db/crud.py` + `routes_scans.py`; cascade delete; ekspor JSON; migrasi `0002` (`target_url` + CHECK) |

### Fase 2 — `safe_net` & URL Analyzer (F1)
| ID | Task | Pri | Owner | Status | Bukti / commit |
|---|---|---|---|---|---|
| T2.1 | `core/safe_net.py` + test SSRF (T-09) | Must | A | ✅ | `61c5dfe` · blokir loopback/private/link-local/metadata/CGNAT, port, DNS rebinding; `test_safe_net.py` |
| T2.2 | `analyzers/features.py`: normalisasi URL + fitur lexical | Must | A | ✅ | `13c3d46` · `extract_url_features`; `test_features.py` |
| T2.3 | Rule `URL_*` lexical + `brands.json`, `suspicious_tlds.json` | Must | A | ✅ | `13c3d46` · rule + data JSON; `test_url_rules.py` |
| T2.4 | Intel: WHOIS umur domain, TLS via `safe_net`, cache `domain_cache` | Must | A | ✅ | `1609e8c` · WHOIS ber-timeout, TLS, cache UPSERT; `test_intel.py` |
| T2.5 | Blocklist lokal (loader + skrip unduh feed) | Must | A | ✅ | `1609e8c` · `analyzers/blocklist.py` |
| T2.6 | Endpoint `POST /analyze/url` + simpan ke DB | Must | A | ✅ | `analyzer.scan_url` + `routes_analyze.py`; `test_api_analyze.py` |

### Fase 3 — ML
| ID | Task | Pri | Owner | Status | Bukti / catatan |
|---|---|---|---|---|
| T3.1 | Unduh/susun dataset URL + `datasets/README.md` | Must | B | ⬜ | Menunggu pengerjaan dataset oleh B |
| T3.2 | `app/analyzers/features.py` + `FEATURE_NAMES`/`url_feature_vector` + test | Must | B | ✅ | `url_feature_vector` (tanpa `registered_domain`); `test_features.py` |
| T3.3 | `ml/train.py` URL model (group split, CV, `metrics.json`, checksums) | Must | B | ⬜ | Menunggu dataset |
| T3.4 | `ml_runtime.py` (checksum, versi nyata, fallback per model) + integrasi | Must | B | ✅ | `ml_runtime.py`; `test_ml_runtime.py` (checksum salah/hilang, parsial, fallback) |
| T3.5 | Dataset teks (Inggris + 150–300 sintetis Indonesia) | Must | B | ⬜ | — |
| T3.6 | Latih text model + integrasi | Must | B | ⬜ | — |
| T3.7 | Endpoint `/model/info` + halaman Metodologi | Must | B/C | 🔄 | Endpoint ✅ `routes_model.py` + `test_model_info.py`; halaman C ⬜ |

### Fase 4 — Pesan & Email (F3, F2)
| ID | Task | Pri | Owner | Status | Bukti / commit |
|---|---|---|---|---|---|
| T4.1 | Rule `MSG_*` + `keywords_id_en.json` + test | Must | A | ✅ | `analyzers/text.py` + data JSON; `test_text_rules.py` |
| T4.2 | `POST /analyze/message` (rule + ML teks + URL ekstraksi) | Must | A | ✅ | `analyzer.scan_message` + `routes_analyze.py` |
| T4.3 | Parser `.eml` (header, auth, link, hash lampiran) | Must | A | ✅ | `analyzers/email.py` (header/auth/link/hash, isi lampiran tak dibuka); `test_email_parser.py` |
| T4.4 | Rule `EML_*` + test dengan fixture | Must | A | ✅ | `analyzers/email.py`; fixture `phish_spf_fail.eml`, `legit_newsletter.eml` |
| T4.5 | `POST /analyze/email` (upload, batas ukuran/MIME, URL maks 10) | Must | A | ✅ | `analyzer.scan_email` + `routes_analyze.py`; batas 2 MB (413), MIME (415) |
| T4.6 | Rate limit + batas ukuran global | Must | A | ✅ | `core/ratelimit.py` (429) + batas ukuran; `test_robustness.py` |

### Fase 5 — Frontend
| ID | Task | Pri | Owner | Status |
|---|---|---|---|---|
| T5.1 | `lib/api.ts`, `lib/types.ts` sesuai API spec | Must | C | ✅ |
| T5.2 | Halaman Analyzer (tab URL/Email/Pesan) + loading/error | Must | C | ✅ |
| T5.3 | Komponen hasil: VerdictBadge, ScoreBar, IndicatorList | Must | C | ✅ (ScoreBreakdown rule+intel; komponen ML/LLM ditunda) |
| T5.4 | Halaman Detail `/scan/[id]` + EmailDetailsCard + ExtractedUrlList | Must | C | ✅ |
| T5.5 | Halaman Riwayat (filter, paginasi, hapus) | Must | C | ✅ |
| T5.6 | Halaman Metodologi | Must | C | 🔄 (statis ✅; bagian metrik model ditunda sampai ML siap) |
| T5.7 | Ekspor JSON | Should | C | ✅ |
| T5.8 | Responsif + polish aksesibilitas | Should | C | ✅ |

### Fase 6 — LLM (Should) ⏭️
| ID | Task | Pri | Owner | Status |
|---|---|---|---|---|
| T6.1–T6.6 | Masking, provider, gateway, integrasi, test prompt injection | Should/Could | B | ⏭️ (opsional) |

### Fase 7 — Finishing
| ID | Task | Pri | Owner | Status |
|---|---|---|---|---|
| T7.1 | Jalankan seluruh skenario uji + tabel aktual + bukti | Must | A *(C bantu screenshot)* | ⬜ |
| T7.2 | Screenshot asli (`06_UIUX_WIREFRAME.md §6`) | Must | C | ⬜ |
| T7.3 | Lengkapi README (10 butir) | Must | C *(A isi bagian backend)* | ⬜ |
| T7.4 | Hardening checklist (`08_SECURITY_ETHICS.md §6`) | Must | A | 🔄 Sebagian | Item backend ✅ (SSRF/rate-limit/batas upload/`.env`/.env.example/non-root); sisa: repo Private, `pip-audit`/`npm audit`, screenshot |
| T7.5 | Rekam & unggah video YouTube 3–5 menit | Must | C *(semua tampil)* | ⬜ |
| T7.6 | Undang dosen, cek akses, isi Google Classroom | Must | A | ⬜ |
| T7.7 | Latihan penjelasan arsitektur (bersama) | Must | A/B/C | ⬜ |

---

## Pembagian tugas (3 orang)

Prinsip desain: **kontrak dulu, kode belakangan** → tiap orang bisa mulai **hari pertama tanpa menunggu**
orang lain, dan **memegang folder berbeda** sehingga **minim bentrok merge**. Kontrak (spesifikasi) sudah
dibekukan di `04_API_SPEC.md` (bentuk API) dan `05_DATABASE_ERD.md` (bentuk DB) — semua orang kode
mengacu ke situ.

| Orang | Peran | Fokus utama | Task |
|---|---|---|---|
| **A — Sheva** | Backend core & Analyzer | DB/skema/scoring/CRUD + analyzer URL, Email, Pesan + keamanan | T1.2–T1.4, T2.1–T2.6, T4.1–T4.6, T7.1, T7.4, T7.6 |
| **B — Anggota B** | ML Engineer | Dataset + training + `ml_runtime` (URL & teks) + LLM opsional | T3.1–T3.7, T6.1–T6.6 |
| **C — Anggota C** | Frontend & demo | Semua halaman/komponen + screenshot + video + README | T5.1–T5.8, T7.2, T7.3, T7.5 |

> Ganti "Anggota B/C" dengan nama asli saat sudah pasti. Beban A memang paling besar (backend
> menyeluruh); bila perlu, C bisa mengambil T1.4 (CRUD) **setelah** T5.1 selesai — tapi hati-hati folder
> `app/api/` (lihat peta file). Koordinasikan agar tak bentrok.

### Kenapa tidak saling menunggu (paralelisasi)

Tiap aliran punya titik mulai yang **tidak bergantung** pada orang lain:

- **C (Frontend) tidak menunggu backend.** Bentuk response sudah pasti di `04_API_SPEC.md`. C menulis
  `lib/types.ts` + `lib/api.ts` dari spec itu, membangun halaman dengan **data mock**, lalu tinggal
  menukar mock → API asli saat backend siap. Tidak ada blocking.
- **B (ML) tidak menunggu A.** Semua kerja B ada di folder `ml/` (dataset, fitur, training) — mandiri.
  B mengekspos **interface** `app/ml_runtime.py`:
  `get_ml_runtime().predict_url(url) -> float | None` dan
  `get_ml_runtime().predict_text(text) -> float | None`
  (kembalikan `None` bila model belum ada). A kode scoring memakai interface ini; selama B belum jadi,
  nilainya `None` → `ml.available=false` dan **scan tetap jalan** (sesuai AC T3.4, memang didesain fallback).
  Jadi A dan B jalan paralel tanpa saling tunggu.
- **A (Backend) tidak menunggu siapa pun** untuk T2.1–T2.3 (safe_net, fitur, rule) — murni logika lokal.
  Scoring (T1.3) & endpoint (T2.6/T4.x) memakai stub `ml_runtime` di atas, bukan model B yang sudah jadi.
- **Integrasi akhir** (frontend ↔ API asli, model ↔ scoring) baru menyatu di "Gelombang 3" — bukan
  prasyarat untuk mulai kerja.

### Peta file (kepemilikan) — kunci anti-bentrok

Usahakan **hanya pemilik** yang mengedit area ini:

| Owner | Folder/file yang dipegang |
|---|---|
| **A** | `backend/app/{db,scoring,analyzers,core/safe_net.py}`, `backend/app/api/{routes_analyze.py,routes_scans.py,routes_meta.py}`, `backend/app/data/*.json`, `backend/app/main.py` (registrasi router), `backend/tests/test_{analyzer,text_rules,email_parser,api_analyze,api_scans,db_integration,robustness}.py` |
| **B** | `backend/ml/**`, `backend/app/ml_runtime.py`, `backend/app/api/routes_model.py`, `backend/tests/test_ml_runtime.py`, `backend/tests/test_model_info.py`, `backend/pyproject.toml` (dependensi ML); shared: `backend/app/analyzers/features.py` (`FEATURE_NAMES`/`url_feature_vector`), `backend/app/core/config.py` (`ML_ARTIFACTS_DIR`), `backend/app/main.py` (1 baris router) |
| **C** | `frontend/**` (semua), `README.md` (bagian 1/2/5/7/10 + screenshot), `docs/` (bila perlu, koordinasi) |

**File bersama (sentuh minimal, umumkan di grup):**
- `backend/app/main.py` — registrasi router. `routes_model` sudah terdaftar (B); router baru lain koordinasi dengan A.
- `backend/app/core/config.py` — tambah setting baru = PR kecil, sebutkan di grup. `ML_ARTIFACTS_DIR` sudah ditambahkan.
- `backend/app/analyzers/features.py` — shared: `FEATURE_NAMES`/`url_feature_vector` untuk ML; mengubahnya = retrain model.
- `backend/pyproject.toml` — dependensi ML (`scikit-learn`, `joblib`) sudah ditambahkan; orang lain jangan sentuh tanpa info.
- `04_API_SPEC.md`, `05_DATABASE_ERD.md`, `STATUS.md`, `10_TASK_BACKLOG.md` — dokumen bersama.

### Aturan anti-bentrok (wajib)

1. **Kontrak dibekukan.** Bentuk response/DB hanya berubah lewat PR kecil yang **meng-update dokumen
   dulu** (`04`/`05`) + kabari tim. Ini mencegah A dan C/C dan B berbeda asumsi.
2. **Satu area = satu pemilik.** Jangan edit folder orang lain; ajukan lewat PR / minta pemilik.
3. **Branch per task** (`feat/T2.6-...`), PR kecil & sering. Merge ke `main` hanya bila **CI hijau**.
4. **Stub dulu, integrasi belakangan.** A pakai `ml_runtime` (stub `None`); C pakai data mock. Jangan
   menunggu modul orang lain selesai untuk mulai.
5. **Tarik `main` tiap pagi** (`git pull --rebase`) agar konflik kecil & cepat selesai.
6. **Test di folder berbeda** (`test_analyzer_*`, `test_ml_*`) untuk hindari bentrok di `tests/`.

### Gelombang kerja (semua bisa mulai Gelombang 1 bersamaan)

| Gelombang | A (Backend) | B (ML) | C (Frontend) |
|---|---|---|---|
| **1 — mulai paralel** | T1.2 → T1.3 → T1.4; lalu T2.1/T2.2/T2.3 | T3.1 → T3.2 → T3.3 (dataset, fitur, train) | T5.1 (`types/api` dari spec) → T5.2/T5.3 (dengan mock) |
| **2 — bangun fitur** | T2.4/T2.5/T2.6 (endpoint URL) → T4.1–T4.6 (pesan/email) | T3.4/T3.5/T3.6 (runtime teks + integrasi), T3.7 | T5.4/T5.5/T5.6 (detail, riwayat, metodologi) |
| **3 — integrasi** | gabungkan endpoint + integrasi `ml_runtime` | serahkan `url_model.pkl` + `text_model.pkl` + `metrics.json` + `checksums.txt` | tukar mock → API asli, T5.7/T5.8 |
| **4 — finishing** | T7.1, T7.4, T7.6 | (bantu T7.1 data ML) | T7.2, T7.3, T7.5 |
| **5 — bersama** | T7.7 latihan penjelasan (semua) | T7.7 | T7.7 |

> Setiap anggota tetap wajib paham seluruh alur (nilai rubrik pemahaman 5%).

## Catatan teknis penting (untuk semua anggota)

- **Menjalankan:** `docker compose up --build` (mode Docker) — default `.env.example` sudah siap. Mode native ada di `README §6`.
- **Akses DB dari host (DBeaver/psql):** host `localhost`, **port `5433`** (dipetakan dari 5432 container agar tidak bentrok dengan PostgreSQL lokal di 5432), database/user `phishlens`, password `change_me_local_only`. DB harus hidup (`docker compose up -d db`).
- **5 tabel fisik** saat ini: `scans`, `indicators`, `extracted_urls`, `domain_cache` (+ `alembic_version` bookkeeping Alembic). Tabel `feedback` **sengaja belum dibuat** (Could/C2 — lihat `05_DATABASE_ERD.md`).
- **Test/lint backend:** `cd backend && .venv/bin/python -m pytest -q && .venv/bin/ruff check .` → saat ini **165 test lulus (PostgreSQL), ruff bersih**. Test memakai **PostgreSQL sungguhan** (bukan SQLite) via `TEST_DATABASE_URL` (default `...@127.0.0.1:5433/phishlens_test`), isolasi transaksi per-test. Test ML memakai model kecil fixture (bukan artefak produksi).
- **DBeaver (Flatpak) & driver PostgreSQL:** unduhan driver otomatis bawaan gagal karena memakai versi dinamis `RELEASE` (tak didukung Maven Central) + IP jaringan diblokir. Jar `postgresql-42.7.13.jar` sudah diunduh manual dari `jdbc.postgresql.org` dan tersedia lokal; pemasangan lewat **Driver Manager → PostgreSQL → Libraries → Add File** (hapus entri `RELEASE`/postgis/waffle yang merah). Alternatif tanpa DBeaver: pakai `psql`.

## Untuk teman: urutan baca

1. `AGENTS.md` (aturan kerja) → 2. `02_MVP_SCOPE.md` (apa yang Must) → 3. **file ini** (kita di mana & porsi-mu) →
4. `03_ARCHITECTURE.md` (cara kerja) → 5. `04_API_SPEC.md` (kontrak API, terutama untuk C) atau
`05_DATABASE_ERD.md` (untuk A) atau `07_ML_PLAN.md` (untuk B) → 6. task-mu di `10_TASK_BACKLOG.md` →
7. setelah selesai, **perbarui file ini**.
