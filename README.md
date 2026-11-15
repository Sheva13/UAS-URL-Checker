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
cp .env.example .env      # isi sesuai kebutuhan; LLM_PROVIDER=none juga berfungsi
docker compose up --build
# Web: http://localhost:3000   API docs: http://localhost:8000/docs
```
Melatih ulang model (opsional): `cd backend && python -m ml.train`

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
