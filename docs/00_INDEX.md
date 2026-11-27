# PhishLens — Paket Dokumen Perancangan

> Nama kerja proyek: **PhishLens** (boleh diganti). Tema 5 — *Phishing Detection* (Tugas Proyek Ethical Hacking, Polines IK-3).
> Dokumen ini dirancang agar bisa dibaca langsung oleh **agentic AI** (Claude Code, Cursor, dsb.) sebagai sumber kebenaran tunggal.

## Daftar dokumen

| File | Isi | Dibaca agent kapan |
|---|---|---|
| `STATUS.md` | **Papan progres** — sampai mana pengerjaan, papan task per fase, pembagian tugas | **Selalu, paling awal** (bersama AGENTS.md) |
| `AGENTS.md` | Aturan kerja agent, konvensi, definition of done | **Selalu**, pertama kali |
| `01_PRD.md` | Masalah, tujuan, persona, kebutuhan fungsional/non-fungsional, traceability ke rubrik | Sebelum mengerjakan fitur apa pun |
| `02_MVP_SCOPE.md` | Batas MVP, in-scope/out-of-scope, urutan prioritas | Saat ragu "perlu dibuat atau tidak" |
| `03_ARCHITECTURE.md` | Komponen, alur data, scoring, struktur folder, keputusan teknis | Sebelum menulis kode backend/frontend |
| `04_API_SPEC.md` | Kontrak REST API + skema JSON | Saat membuat endpoint / klien API |
| `05_DATABASE_ERD.md` | ERD + DDL PostgreSQL | Saat membuat model/migrasi |
| `06_UIUX_WIREFRAME.md` | Halaman, wireframe ASCII, komponen, state UI | Saat membuat frontend |
| `07_ML_PLAN.md` | Dataset, fitur, training, evaluasi, artefak `url_model.pkl`/`text_model.pkl`, checksum | Saat mengerjakan folder `ml/` |
| `08_SECURITY_ETHICS.md` | Threat model, anti-SSRF, prompt injection, privasi, etika | Saat menyentuh input/jaringan/LLM |
| `09_TEST_PLAN.md` | Skenario uji, sampel data sintetis, template bukti | Saat menulis test & README bagian pengujian |
| `10_TASK_BACKLOG.md` | Epic, user story, acceptance criteria, urutan kerja | Saat memilih tugas berikutnya |
| `11_REPO_SETUP.md` | Template README, `.env.example`, Docker Compose, CI, aturan Git, checklist pengumpulan | Saat setup repo & finishing |

## Urutan baca untuk agent baru

1. `AGENTS.md` → 2. `STATUS.md` (kondisi terkini) → 3. `02_MVP_SCOPE.md` → 4. `03_ARCHITECTURE.md` → 5. dokumen yang relevan dengan tugas → 6. `10_TASK_BACKLOG.md` (ambil 1 task).

## Cara memberi tugas ke agent (template prompt)

```
Baca AGENTS.md, 02_MVP_SCOPE.md, dan 03_ARCHITECTURE.md.
Kerjakan task <ID dari 10_TASK_BACKLOG.md>.
Ikuti acceptance criteria-nya, tulis test, jalankan test + lint, lalu ringkas perubahan.
Jangan mengerjakan hal di luar task tersebut.
```

## Keputusan yang sudah dikunci

| Topik | Keputusan |
|---|---|
| Frontend | Next.js (App Router) + TypeScript + Tailwind |
| Backend | FastAPI (Python 3.12) + Pydantic v2 + SQLAlchemy 2 + Alembic |
| Database | PostgreSQL 16 |
| Detektor | Rule engine + ML klasik (scikit-learn) + threat intel; **LLM hanya penjelas/penyesuai terbatas** |
| LLM | Cloud API provider lewat lapisan abstraksi (`LLM_PROVIDER`), Ollama sebagai opsi lokal, `none` = nonaktif |
| Deploy | Docker Compose (web, api, db) |
| Repo | GitHub **Private**, undang `rofiq.fauzi@dsn.polines.ac.id` (⚠️ status aktual `Sheva13/UAS-URL-Checker`: **PUBLIK** — harus diubah ke Private, lihat `11_REPO_SETUP.md §1`) |

## Hal yang belum diketahui (isi sendiri)

- Nama/NIM anggota kelompok (maks. 3 orang).
- Tanggal batas pengumpulan → petakan ke fase di `10_TASK_BACKLOG.md`.
- Provider LLM yang dipakai (Gemini / Groq / Claude / Ollama) → set di `.env`.
