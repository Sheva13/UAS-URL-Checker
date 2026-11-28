import Link from "next/link";

import {
  card,
  cardBody,
  cardHeader,
  cardTitle,
  dashedNote,
  linkMuted,
  sectionLabel,
} from "@/lib/ui";

const scoreRows = [
  { label: "Komponen rule", value: "45%" },
  { label: "Komponen intel", value: "15%" },
  { label: "Normalisasi bobot", value: "Otomatis" },
  { label: "Ambang aman", value: "< 30" },
  { label: "Ambang phishing", value: "≥ 70" },
];

const ethicsNotes = [
  "Analisis bersifat pasif: tautan tidak dibuka.",
  "Jangan menguji layanan tanpa izin pemiliknya.",
  "Hasil “aman” bukan jaminan mutlak.",
];

/** Sidebar halaman Analyzer: info penilaian + catatan etika (tanpa ML). */
export function AnalyzerSidebar() {
  return (
    <aside className="space-y-5">
      <section className={card}>
        <div className={cardHeader}>
          <h2 className={cardTitle}>Info penilaian</h2>
        </div>
        <div className={cardBody}>
          <dl className="divide-y divide-neutral-200 border-y border-neutral-200">
            {scoreRows.map((row) => (
              <div key={row.label} className="flex items-center justify-between gap-3 py-2">
                <dt className="text-xs text-neutral-600">{row.label}</dt>
                <dd className="font-mono text-xs font-bold text-neutral-900">{row.value}</dd>
              </div>
            ))}
          </dl>

          <p className={`mt-4 ${dashedNote}`}>
            Skor akhir dihitung dari komponen aturan dan intel. Komponen yang tidak
            tersedia tidak dihitung.
          </p>

          <Link href="/methodology" className={`mt-3 inline-block ${linkMuted}`}>
            Buka metodologi →
          </Link>
        </div>
      </section>

      <section className={card}>
        <div className={cardHeader}>
          <h2 className={cardTitle}>Catatan etika</h2>
        </div>
        <div className={cardBody}>
          <h3 className="sr-only">Panduan penggunaan</h3>
          <ul className="space-y-2.5">
            {ethicsNotes.map((note) => (
              <li key={note} className="flex gap-2 text-sm text-neutral-700">
                <span aria-hidden="true" className="font-mono text-neutral-400">
                  ▸
                </span>
                <span>{note}</span>
              </li>
            ))}
          </ul>
          <p className={`mt-4 ${sectionLabel}`}>Gunakan secara bertanggung jawab.</p>
        </div>
      </section>
    </aside>
  );
}
