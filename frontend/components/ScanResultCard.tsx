import Link from "next/link";

import { ScoreBar } from "./ScoreBar";
import { VerdictBadge } from "./VerdictBadge";

import {
  formatDateTime,
  SEVERITY_LABEL,
  SEVERITY_ORDER,
  SEVERITY_STYLE,
  TYPE_LABEL,
} from "@/lib/format";
import {
  btnSecondary,
  card,
  cardBody,
  cardHeader,
  cardTitle,
  dashedNote,
  linkMuted,
  sectionLabel,
} from "@/lib/ui";
import type { ScanResult } from "@/lib/types";

type ScanResultCardProps = {
  result: ScanResult | null;
};

/** Ringkasan hasil (gaya "HASIL TERBARU" pada mockup). */
export function ScanResultCard({ result }: ScanResultCardProps) {
  if (!result) {
    return (
      <section className={card}>
        <div className={cardHeader}>
          <h2 className={cardTitle}>Hasil terbaru</h2>
        </div>
        <div className={cardBody}>
          <p className={dashedNote}>
            Belum ada hasil. Jalankan analisis untuk melihat ringkasan verdict, skor,
            dan indikator utama.
          </p>
        </div>
      </section>
    );
  }

  const topIndicators = [...result.indicators]
    .sort(
      (a, b) =>
        SEVERITY_ORDER[b.severity] - SEVERITY_ORDER[a.severity] || b.weight - a.weight,
    )
    .slice(0, 3);

  return (
    <section className={card}>
      <div className={cardHeader}>
        <h2 className={cardTitle}>Hasil terbaru</h2>
        <Link href={`/scan/${result.id}`} className={linkMuted}>
          Lihat detail →
        </Link>
      </div>

      <div className={cardBody}>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <VerdictBadge verdict={result.verdict} />
          <p className="font-mono text-xl font-bold tracking-tight text-neutral-900">
            Skor {result.risk_score}/100
          </p>
          <span className="ml-auto font-mono text-[10px] uppercase tracking-[0.08em] text-neutral-500">
            {TYPE_LABEL[result.type]} · {formatDateTime(result.created_at)}
          </span>
        </div>

        <p className="mt-3 truncate border border-neutral-200 bg-neutral-50 px-2.5 py-1.5 font-mono text-xs text-neutral-600">
          {result.input_preview}
        </p>

        <div className="mt-4">
          <ScoreBar score={result.risk_score} verdict={result.verdict} showScale />
        </div>

        <div className="mt-5">
          <h3 className={sectionLabel}>{topIndicators.length} indikator utama</h3>

          {topIndicators.length === 0 ? (
            <p className="mt-2 border border-dashed border-neutral-400 p-3 text-sm text-neutral-600">
              Tidak ada indikator yang mencurigakan.
            </p>
          ) : (
            <ul className="mt-2 divide-y divide-neutral-200 border-y border-neutral-300">
              {topIndicators.map((indicator, index) => {
                const style = SEVERITY_STYLE[indicator.severity];

                return (
                  <li
                    key={`${indicator.id}-${index}`}
                    className="flex items-center gap-2 py-2"
                  >
                    <span aria-hidden="true" className="w-4 text-center text-sm">
                      {style.icon}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-sm text-neutral-800">
                      {indicator.title}
                    </span>
                    <span
                      className={`shrink-0 border px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-[0.06em] ${style.badge}`}
                    >
                      {SEVERITY_LABEL[indicator.severity]}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="mt-4 flex justify-end">
          <Link href={`/scan/${result.id}`} className={btnSecondary}>
            Lihat detail
          </Link>
        </div>
      </div>
    </section>
  );
}
