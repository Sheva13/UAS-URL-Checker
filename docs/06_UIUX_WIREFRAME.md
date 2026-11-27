# 06 — UI/UX & Wireframe

Bahasa UI: Indonesia. Gaya: bersih, informatif, fokus pada keterbacaan hasil. Responsif (mobile ≥ 360 px). Tema terang sebagai default (dark = Could).

## 1. Peta halaman

| Route | Halaman | Tujuan |
|---|---|---|
| `/` | Analyzer | Input 3 jenis, hasil ringkas |
| `/scan/[id]` | Detail Hasil | Skor, indikator, email details, LLM, ekspor |
| `/history` | Riwayat | Daftar + filter + hapus |
| `/methodology` | Metodologi | Cara kerja, versi model, metrik, keterbatasan, etika |

Navigasi atas: **Analisis · Riwayat · Metodologi**. Footer: peringatan etika singkat.

## 2. Wireframe

Mockup visual (placeholder, bukan hasil akhir): [`mockups/phishlens_analyzer_wireframe.svg`](mockups/phishlens_analyzer_wireframe.svg) · [PNG](mockups/phishlens_analyzer_wireframe.png). Gambar ini hanya alat bantu diskusi layout; teks wireframe di bawah tetap menjadi acuan.

### 2.1 `/` Analyzer

```
┌──────────────────────────────────────────────────────────────┐
│ PhishLens            Analisis   Riwayat   Metodologi         │
├──────────────────────────────────────────────────────────────┤
│  Periksa apakah tautan, email, atau pesan ini phishing       │
│                                                              │
│  [ URL ]  [ Email (.eml) ]  [ Pesan teks ]      ← tab        │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ https://contoh.com/login                                  │ │
│ └──────────────────────────────────────────────────────────┘ │
│  [x] Gunakan penjelasan AI (jika tersedia)                   │
│  [        Analisis        ]                                  │
│                                                              │
│  ── Hasil terbaru ─────────────────────────────────────────  │
│  ┌──────────────────────────────────────────────────────┐    │
│  │ ● PHISHING            Skor 87/100  [██████████░░]     │    │
│  │ 3 indikator utama:                                    │    │
│  │  ▲ Domain meniru brand (high)                         │    │
│  │  ▲ Domain berumur 5 hari (high)                       │    │
│  │  ▲ Tanpa HTTPS (low)                                  │    │
│  │ [ Lihat detail ]                                      │    │
│  └──────────────────────────────────────────────────────┘    │
│  ⚠ Hanya analisis pasif. Jangan menguji layanan tanpa izin.  │
└──────────────────────────────────────────────────────────────┘
```
Tab Email: area drag-and-drop `.eml` (maks. 2 MB), nama file terpilih, tombol Analisis.
Tab Pesan: textarea (counter 0/5000).

### 2.2 `/scan/[id]` Detail

```
┌──────────────────────────────────────────────────────────────┐
│ ← Kembali                              [Ekspor JSON] [Hapus] │
│ ● PHISHING   87/100   · URL · 15 Nov 2026 16:00 · 1,8 dtk    │
│ ┌ Ringkasan skor ─────────────────────────────────────────┐  │
│ │ Rule 78 | ML 92 | Intel 60 | Penyesuaian AI +3           │  │
│ └──────────────────────────────────────────────────────────┘  │
│ ┌ Penjelasan AI (opsional) ───────────────────────────────┐  │
│ │ "Tautan ini meniru situs bank ..."   jenis: impersonasi  │  │
│ └──────────────────────────────────────────────────────────┘  │
│ ┌ Yang sebaiknya Anda lakukan ────────────────────────────┐  │
│ │ 1. Jangan buka tautan  2. Jangan masukkan OTP ...        │  │
│ └──────────────────────────────────────────────────────────┘  │
│ ┌ Indikator (filter: semua/high+) ────────────────────────┐  │
│ │ ▲ high  URL_TYPOSQUAT   Domain meniru brand  +30         │  │
│ │         bukti: bca-verifikasi                            │  │
│ │ ● med   URL_SUSPICIOUS_TLD ...                           │  │
│ └──────────────────────────────────────────────────────────┘  │
│ ┌ Detail email (hanya tipe email) ────────────────────────┐  │
│ │ From / Reply-To / Return-Path | SPF ✗ DKIM – DMARC ✗     │  │
│ │ Link: teks ≠ tujuan ⚠ | Lampiran: form.html (.html) ⚠    │  │
│ └──────────────────────────────────────────────────────────┘  │
│ ┌ URL yang ditemukan ─────────────────────────────────────┐  │
│ │ http://... → 87 phishing   [Buka detail]                  │  │
│ └──────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

### 2.3 `/history`

```
┌──────────────────────────────────────────────────────────────┐
│ Filter: [Tipe ▾] [Verdict ▾] [Cari…        ]                 │
│ ┌──────┬────────┬──────────────────────────┬──────┬─────────┐ │
│ │Waktu │ Tipe   │ Input                    │ Skor │ Verdict │ │
│ ├──────┼────────┼──────────────────────────┼──────┼─────────┤ │
│ │16:00 │ URL    │ http://bca-verif...      │ 87   │ ● Phish │ │
│ │15:58 │ Pesan  │ Paket Anda tertahan...   │ 64   │ ● Curig │ │
│ └──────┴────────┴──────────────────────────┴──────┴─────────┘ │
│ [‹ Sebelumnya]  Halaman 1/3  [Berikutnya ›]                  │
└──────────────────────────────────────────────────────────────┘
```
Klik baris → detail. Ikon hapus dengan konfirmasi.

### 2.4 `/methodology`

Bagian: (1) Alur analisis (diagram), (2) Komponen penilaian + bobot, (3) Model ML: versi, tanggal latih, dataset, metrik (dari `/model/info`; bila `url_model`/`text_model` bernilai `null`, tampilkan "Model belum tersedia"), (4) Peran AI & batasannya, (5) Keterbatasan & false positive/negative, (6) Etika & privasi.

## 3. Komponen

| Komponen | Props utama |
|---|---|
| `ScanForm` | tab aktif, handler submit, loading, error |
| `VerdictBadge` | verdict, score |
| `ScoreBar` | score 0–100 |
| `IndicatorList` | indicators, filter severity |
| `ScoreBreakdown` | scores |
| `LlmCard` | llm (tampil "AI nonaktif" bila disabled) |
| `EmailDetailsCard` | email |
| `ExtractedUrlList` | extracted_urls |
| `HistoryTable` | items, pagination, filter |
| `EthicsNotice` | — |

## 4. State UI

| Keadaan | Perilaku |
|---|---|
| Loading | Tombol disabled + spinner; teks "Menganalisis…" (email: "Mengurai email…") |
| Error validasi | Pesan merah di bawah input, tidak mengosongkan input |
| Error jaringan/API | Banner "Server tidak dapat dihubungi", tombol coba lagi |
| LLM nonaktif/gagal | Kartu AI menampilkan "Penjelasan AI tidak tersedia", hasil lain tetap tampil |
| Model ML belum tersedia | Halaman Metodologi menampilkan "Model belum tersedia" (bukan error); hasil scan tetap memakai rule+intel |
| Riwayat kosong | "Belum ada analisis. Coba periksa sebuah URL." |
| Hasil safe | Tetap tampilkan catatan "Aman bukan jaminan mutlak" |

## 5. Warna & severity

| Elemen | Warna |
|---|---|
| safe | hijau |
| suspicious | kuning/ambar |
| phishing | merah |
| severity info/low/medium/high/critical | abu / biru / kuning / oranye / merah |

Jangan mengandalkan warna saja: sertakan ikon dan teks verdict.

## 6. Pedoman screenshot untuk README

Ambil dari aplikasi nyata (bukan mockup): (1) Analyzer kosong, (2) hasil URL phishing, (3) hasil URL aman, (4) hasil email dengan SPF fail, (5) hasil pesan "paket", (6) detail dengan penjelasan AI, (7) riwayat, (8) Metodologi, (9) output `pytest` lulus, (10) terminal `docker compose up`. Beri keterangan pada setiap gambar. Sembunyikan API key/kredensial.
