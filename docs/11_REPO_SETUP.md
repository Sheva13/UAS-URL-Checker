# 11 — Repo Setup, README, CI, Git & Pengumpulan

## 1. Langkah awal repo (GitHub Private)

> ⚠️ **Status aktual repo (dicek 2026-11-15):** Repo `Sheva13/UAS-URL-Checker` saat ini **PUBLIK** (`private: false`).
> Ini **belum memenuhi syarat tugas** yang mewajibkan repo **Private**. Jangan mengasumsikan repo sudah Private —
> **selalu periksa ulang** visibilitasnya (GitHub API `private` field / Settings repo).
> **Tindakan yang harus dilakukan:** ubah ke Private (Settings → Danger Zone → Change repository visibility → Change to private),
> lalu undang dosen. Lihat langkah di bawah.

1. Buat repo **Private** (mis. `phishlens`). Jangan pernah mengubah ke Public.
2. Undang collaborator dosen: Settings → Collaborators → Add people → `rofiq.fauzi@dsn.polines.ac.id`. Jika GitHub tidak menemukan akun lewat email, minta **username GitHub** dosen lewat Google Classroom.
3. Undang anggota kelompok sesuai kebutuhan.
4. Pastikan dosen **sudah menerima** undangan sebelum batas pengumpulan.
5. Salin paket dokumen ini ke `docs/` dan `AGENTS.md` ke root. **Jangan** membuat `CLAUDE.md` (proyek ini tidak memakainya).
6. Aktifkan branch protection `main` (opsional): wajib PR + CI hijau.

## 2. `.gitignore` (inti)

```
# rahasia & env
.env
.env.*
!.env.example

# python
__pycache__/
*.pyc
.venv/
.pytest_cache/
.ruff_cache/
.coverage

# node
node_modules/
.next/
out/

# data & model besar
# Dataset mentah tidak di-commit; teks sintetis kecil boleh (tanpa PII).
backend/ml/datasets/*
!backend/ml/datasets/README.md
!backend/ml/datasets/text_id.jsonl
*.csv
!backend/tests/fixtures/*.csv
*.sqlite3
# Artefak model (.pkl) boleh di-commit bila < 25 MB (lihat AGENTS.md §5).

# OS/IDE
.DS_Store
.idea/
.vscode/
```

## 3. `.env.example`

Mendukung **dua mode** (Docker & Native). Nilai default = **Docker**. Untuk **native**, ganti
`DATABASE_URL` host `db` → `localhost` dan `OLLAMA_BASE_URL` `host.docker.internal` → `localhost`
(ditandai `[NATIVE]`). Salin: `cp .env.example .env`.

```dotenv
# --- Database ---
POSTGRES_USER=phishlens
POSTGRES_PASSWORD=change_me_local_only
POSTGRES_DB=phishlens
# [DOCKER] host = db  |  [NATIVE] ganti "db" -> "localhost"
DATABASE_URL=postgresql+psycopg://phishlens:change_me_local_only@db:5432/phishlens

# --- API ---
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
MAX_EML_BYTES=2097152
RATE_LIMIT_PER_MINUTE=30

# --- Analisis ---
ENABLE_ACTIVE_CHECKS=true
ENABLE_REDIRECT_EXPAND=false
ACTIVE_CHECK_TIMEOUT_SECONDS=4

# --- ML ---
# Kosong = backend/ml/artifacts (default).
ML_ARTIFACTS_DIR=

# --- LLM (opsional) ---
# none | gemini | groq | anthropic | ollama
LLM_PROVIDER=none
LLM_MODEL=
LLM_API_KEY=
# [DOCKER] host.docker.internal  |  [NATIVE] ganti -> http://localhost:11434
OLLAMA_BASE_URL=http://host.docker.internal:11434
LLM_TIMEOUT_SECONDS=15

# --- Frontend ---
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
```

> Mode native (tanpa Docker/WSL): jalankan `uvicorn` + `npm run dev` lokal dengan PostgreSQL 16
> lokal. Langkah lengkap ada di `README.md §6`. Kode tidak berubah — hanya `.env` per lingkungan.

## 4. `docker-compose.yml`

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - pgdata:/var/lib/postgresql/data
    # Akses DB dari host (mis. DBeaver): localhost:5433.
    # Dipetakan ke 5433 agar tidak bentrok dengan PostgreSQL lokal di 5432.
    ports:
      - "5433:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    build: ./backend
    env_file: .env
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "8000:8000"
    command: >
      sh -c "alembic upgrade head &&
             uvicorn app.main:app --host 0.0.0.0 --port 8000"
    extra_hosts:
      - "host.docker.internal:host-gateway"

  web:
    build: ./frontend
    env_file: .env
    depends_on:
      - api
    ports:
      - "3000:3000"

volumes:
  pgdata:
```

### `backend/Dockerfile` (non-root)

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir .
COPY . .
RUN useradd -m appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### `frontend/Dockerfile`

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
USER node
EXPOSE 3000
CMD ["npm", "run", "start"]
```

## 5. CI — `.github/workflows/ci.yml`

```yaml
name: ci
on:
  push: { branches: [main] }
  pull_request:

jobs:
  backend:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16-alpine
        env: { POSTGRES_USER: test, POSTGRES_PASSWORD: test, POSTGRES_DB: test }
        ports: ["5432:5432"]
        options: >-
          --health-cmd "pg_isready -U test" --health-interval 5s
          --health-timeout 3s --health-retries 10
    env:
      DATABASE_URL: postgresql+psycopg://test:test@localhost:5432/test
      LLM_PROVIDER: none
    defaults: { run: { working-directory: backend } }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -e ".[dev]"
      - run: ruff check . && ruff format --check .
      - run: alembic upgrade head
      - run: pytest -q --maxfail=1

  frontend:
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: frontend } }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "22", cache: npm, cache-dependency-path: frontend/package-lock.json }
      - run: npm ci
      - run: npm run lint
      - run: npm run build
```

## 6. Aturan Git

| Aspek | Aturan |
|---|---|
| Branch utama | `main` selalu bisa dijalankan |
| Branch kerja | `feat/<id>-<slug>`, `fix/<slug>`, `docs/<slug>` |
| Commit | Conventional Commits: `feat(url): tambah rule typosquat` |
| PR | Judul = ID task; deskripsi: apa, cara uji, dokumen yang diperbarui |
| Merge | Squash merge; CI harus hijau |
| Dilarang | commit `.env`, API key, dataset besar, `.eml` asli milik orang lain |
| Jika rahasia ter-commit | **Revoke key segera**, lalu bersihkan history (`git filter-repo`); jangan hanya menghapus di commit baru |

## 7. Template README.md (selaras 10 butir wajib tugas)

````markdown
# PhishLens — Phishing Detection

> Tugas Proyek Ethical Hacking · Teknik Informatika Polines · Tema 5

## 1. Identitas Proyek
- Judul: PhishLens
- Anggota: <Nama / NIM>, <Nama / NIM>
- Latar belakang: <2–3 kalimat tentang phishing & modus lokal>
- Tujuan: <...>
- Ruang lingkup: URL, email (.eml), pesan teks. Analisis pasif; tidak membuka konten target.

## 2. Fitur Utama & Contoh Kasus
| Fitur | Deskripsi | Contoh kasus |
|---|---|---|
| URL Analyzer | ... | Cek tautan dari SMS |
| Email Analyzer | ... | Unggah .eml mencurigakan |
| Message Analyzer | ... | Tempel pesan "paket tertahan" |
| Riwayat & Laporan | ... | Lihat & ekspor hasil |

## 3. Arsitektur Sistem
<diagram komponen Mermaid dari docs/03_ARCHITECTURE.md>

## 4. Desain & Cara Kerja
<sequence diagram + rumus scoring + katalog rule ringkas>

## 5. Stack Teknologi & Alasan
| Komponen | Teknologi | Alasan |
|---|---|---|

**AI/Model:** <Tools AI untuk pengembangan: ... | Model LLM aplikasi: provider/model/versi atau "Tidak menggunakan LLM" | Peran AI: ...>
**Model ML:** RandomForest (URL), TF-IDF+LogReg (teks). Metrik: <aktual>.

## 6. Instalasi & Menjalankan
```bash
git clone <repo-private>
cd phishlens
cp .env.example .env      # isi sesuai kebutuhan; LLM_PROVIDER=none juga berfungsi
docker compose up --build
# Web: http://localhost:3000   API docs: http://localhost:8000/docs
```
Melatih ulang model (opsional): `cd backend && python -m ml.train`
Local LLM (opsional): <model, tag, kebutuhan minimum, cara menjalankan Ollama>

## 7. Screenshot
<gambar asli + keterangan: beranda, hasil URL, hasil email, hasil pesan, riwayat, metodologi, pytest>

## 8. Pengujian
<tabel skenario T-xx: input, diharapkan, aktual, status, bukti, kesimpulan>
<metrik ML: precision/recall/F1/confusion matrix>

## 9. Keterbatasan, Keamanan & Etika
<false positive/negative, data Indonesia sintetis, risiko LLM, privasi, hasil "aman" bukan jaminan>

## 10. Video Demo
[Tonton di YouTube](<link>) (3–5 menit)

## Penggunaan AI
<Rinci: alat AI yang dipakai untuk membuat kode/dokumen, model LLM di aplikasi, peran masing-masing. Jika tidak ada: "Tidak menggunakan AI".>
````

> Catatan jujur: bagian "Penggunaan AI" wajib mencerminkan kenyataan, termasuk bila pengembangan dibantu agentic AI.

## 8. Skrip video demo (3–5 menit)

| Waktu | Isi |
|---|---|
| 0:00–0:30 | Perkenalan: judul, anggota, masalah phishing |
| 0:30–1:00 | Arsitektur singkat (diagram) + peran ML/rule/LLM |
| 1:00–2:00 | Demo URL: T-01 aman vs T-02 phishing; tunjukkan indikator |
| 2:00–3:00 | Demo email `.eml` (SPF fail, link mismatch) dan pesan "paket tertahan" |
| 3:00–3:45 | Fitur AI: penjelasan + uji prompt injection; lalu SSRF ditolak |
| 3:45–4:30 | Riwayat, metodologi (metrik), `pytest` hijau |
| 4:30–5:00 | Keterbatasan & penutup |

Tips: gunakan resolusi 1080p, zoom pada indikator, **jangan menampilkan API key/kredensial**, unggah sebagai Public atau Unlisted dan uji dari akun lain.

## 9. Format Google Classroom (isi cepat)

| Kolom | Isi |
|---|---|
| Judul proyek | PhishLens — Phishing Detection |
| Nama kelompok & anggota | <...> |
| Ringkasan & tiga fitur utama | Web app deteksi phishing; (1) URL Analyzer, (2) Email Analyzer, (3) Message Analyzer (+ riwayat & laporan) |
| Teknologi/framework | Next.js, FastAPI, PostgreSQL, scikit-learn, Docker Compose |
| Tools AI & model LLM | <...> atau "Tidak menggunakan AI" |
| Link repo Private | <...> |
| Konfirmasi undangan dosen | Sudah mengundang `rofiq.fauzi@dsn.polines.ac.id` dan undangan diterima pada <tanggal> |
| URL aplikasi | Lokal (tidak di-hosting) |
| Link video | <...> |
| Petunjuk menjalankan | Lihat README bagian 6 |

## 10. Checklist akhir sebelum submit

- [ ] Repo **Private**; dosen sudah menerima undangan & bisa membuka
- [ ] Tidak ada rahasia di repo maupun history
- [ ] `docker compose up --build` dari clone bersih berhasil
- [ ] 3 fitur berfungsi; `LLM_PROVIDER=none` juga berfungsi
- [ ] ≥ 3 skenario uji (target 8) dengan hasil aktual + bukti
- [ ] Screenshot asli (bukan mockup) ber-keterangan
- [ ] README 10 butir lengkap + diagram + bagian Penggunaan AI
- [ ] Video 3–5 menit, Public/Unlisted, tanpa data sensitif
- [ ] Setiap anggota bisa menjelaskan arsitektur, alur data, dan memodifikasi kode kecil saat demo
- [ ] Link dikumpulkan lewat Google Classroom
