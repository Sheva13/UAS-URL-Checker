# PhishLens — Phishing Detection

> Tugas Proyek Ethical Hacking · Teknik Informatika Polines · Tema 5

Aplikasi web untuk mendeteksi phishing pada **URL**, **email (`.eml`)**, dan **pesan teks** (SMS/WhatsApp). Setiap analisis menghasilkan verdict, skor 0–100, daftar indikator (alasan), dan rekomendasi tindakan. Analisis bersifat **pasif** — tidak pernah membuka atau mengeksekusi konten target.

> Dokumentasi perancangan lengkap ada di [`docs/`](docs/). Aturan kerja agent di [`AGENTS.md`](AGENTS.md).

## 1. Identitas Proyek
- Judul: PhishLens
- Anggota: <Nama / NIM>, <Nama / NIM> (maks. 3 orang) — *isi nanti*
- Latar belakang: <2–3 kalimat tentang phishing & modus lokal> — *isi nanti*
- Tujuan: <...> — *isi nanti*
- Ruang lingkup: URL, email (.eml), pesan teks. Analisis pasif; tidak membuka konten target.

## 2. Fitur Utama & Contoh Kasus
| Fitur | Deskripsi | Contoh kasus |
|---|---|---|
| URL Analyzer | Analisis lexical, typosquatting, umur domain, TLS, blocklist + ML URL | Cek tautan dari SMS |
| Email Analyzer | Parse `.eml`: SPF/DKIM/DMARC, mismatch pengirim, link, lampiran + teks | Unggah .eml mencurigakan |
| Message Analyzer | Pola social engineering + ML teks | Tempel pesan "paket tertahan" |
| Riwayat & Laporan | Simpan, filter, detail, ekspor hasil | Lihat & ekspor hasil |

## 3. Arsitektur Sistem
<diagram komponen Mermaid dari docs/03_ARCHITECTURE.md> — *isi nanti*

## 4. Desain & Cara Kerja
<sequence diagram + rumus scoring + katalog rule ringkas> — *isi nanti*

## 5. Stack Teknologi & Alasan
| Komponen | Teknologi | Alasan |
|---|---|---|
| Frontend | Next.js (App Router) + TypeScript + Tailwind | — |
| Backend | FastAPI (Python 3.12) + Pydantic v2 | — |
| Database | PostgreSQL 16 | — |
| ML | scikit-learn (RandomForest, TF-IDF + LogReg) | — |
| LLM | Provider opsional (gemini/groq/anthropic/ollama/none) | — |
| Deploy | Docker Compose (web, api, db) | — |

**AI/Model:** <...>
**Model ML:** RandomForest (URL), TF-IDF+LogReg (teks). Metrik: <aktual> — *isi nanti*.

## 6. Instalasi & Menjalankan

```bash
git clone <repo-private>
cd phishlens
cp .env.example .env      # Windows CMD: copy .env.example .env
```

Proyek bisa dijalankan **dua cara**. Nilai default di `.env.example` sudah siap untuk **Docker**.

### A) Dengan Docker (disarankan, lintas OS) — paling gampang
Prasyarat: **Docker + Docker Compose**. Di **Windows/macOS**: install **Docker Desktop**
(di Windows aktifkan **WSL2**). Di **Linux**: Docker Engine + plugin compose.
```bash
docker compose up --build
# Web: http://localhost:3000    API docs: http://localhost:8000/docs
```
Semua service (db, api, web) jalan dan **migrasi DB otomatis** (`alembic upgrade head`).

> Akses database dari host (mis. **DBeaver**): host `localhost`, port **5433**, database/user `phishlens`,
> password sesuai `.env` (`change_me_local_only`). Port 5433 dipakai agar tidak bentrok dengan
> PostgreSQL lokal di 5432.
>
> > **DBeaver & driver PostgreSQL (catatan):** unduhan driver otomatis bawaan DBeaver bisa gagal
> > (versi dinamis `RELEASE` tak lagi didukung Maven Central, dan sebagian jaringan diblokir). Solusi
> > cepat: unduh `postgresql-42.7.13.jar` dari `https://jdbc.postgresql.org/download/` lalu
> > **Driver Manager → PostgreSQL → Edit → Libraries → Add File** (hapus entri `RELEASE`/postgis/waffle
> > yang merah). Alternatif tanpa DBeaver — pakai `psql`:
> > `PGPASSWORD=change_me_local_only psql -h 127.0.0.1 -p 5433 -U phishlens -d phishlens`.

> **Progres pengerjaan:** lihat **[`docs/STATUS.md`](docs/STATUS.md)** (papan progres + pembagian tugas).

### B) Native (tanpa Docker) — tanpa WSL, cocok bila tak mau Docker
Prasyarat: **Python 3.12**, **Node.js 22 LTS**, **PostgreSQL 16** (jalan sebagai service).
Lalu **ubah `.env`**: `DATABASE_URL` host `db` → `localhost` (lihat komentar `[NATIVE]` di `.env.example`).

Backend:
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1   | CMD: .venv\Scripts\activate
# Linux/macOS:        source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload        # http://localhost:8000/docs
```
Frontend (terminal lain):
```bash
cd frontend
npm ci
npm run dev                          # http://localhost:3000
```

> **Catatan Windows (native):** jika PowerShell menolak aktivasi venv, jalankan
> `Set-ExecutionPolicy -Scope Process RemoteSigned` satu kali. Jika `uvicorn` tak dikenali,
> pakai `python -m uvicorn app.main:app --reload`.

Melatih ulang model (opsional): `cd backend && python -m ml.train`

> **Dev native → deploy Docker itu normal:** kode tidak berubah; cukup sesuaikan `.env`
> per lingkungan. Untuk deploy, kembali ke cara A (`docker compose up --build`).

## 7. Screenshot
<gambar asli + keterangan> — *isi nanti*

## 8. Pengujian
<tabel skenario T-xx: input, diharapkan, aktual, status, bukti, kesimpulan> — *isi nanti*

## 9. Keterbatasan, Keamanan & Etika
<false positive/negative, data Indonesia sintetis, risiko LLM, privasi, hasil "aman" bukan jaminan> — *isi nanti*

## 10. Video Demo
[Tonton di YouTube](<link>) (3–5 menit) — *isi nanti*

## Penggunaan AI
<Rinci alat AI & model LLM yang dipakai> — *isi nanti*
