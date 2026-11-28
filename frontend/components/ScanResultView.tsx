import Link from "next/link";

import { EmailDetailsCard } from "./EmailDetailsCard";
import { ExtractedUrlList } from "./ExtractedUrlList";
import { IndicatorList } from "./IndicatorList";
import { ScoreBar } from "./ScoreBar";
import { ScoreBreakdown } from "./ScoreBreakdown";
import { VerdictBadge } from "./VerdictBadge";

import { formatDateTime, formatDuration, TYPE_LABEL } from "@/lib/format";
import type { ScanResult } from "@/lib/types";

type ScanResultViewProps = {
  result: ScanResult;
  /** Tampilkan tautan ke halaman detail (dipakai di halaman Analyzer). */
  showDetailLink?: boolean;
};

/** Tampilan lengkap satu hasil analisis (ringkas maupun halaman detail). */
export function ScanResultView({ result, showDetailLink = false }: ScanResultViewProps) {
  const duration = formatDuration(result.duration_ms);

  return (
    <article className="space-y-4">
      <header className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          <VerdictBadge verdict={result.verdict} />
          <p className="text-sm text-slate-500">
            {TYPE_LABEL[result.type]} · {formatDateTime(result.created_at)}
            {duration ? ` · ${duration}` : ""}
          </p>
          {showDetailLink && (
            <Link
              href={`/scan/${result.id}`}
              className="ml-auto rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
            >
              Lihat detail →
            </Link>
          )}
        </div>

        <p className="mt-3 break-all rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
          {result.input_preview}
        </p>

        <div className="mt-4">
          <ScoreBar score={result.risk_score} verdict={result.verdict} />
        </div>
      </header>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <ScoreBreakdown scores={result.scores} riskScore={result.risk_score} />
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">
          Yang sebaiknya Anda lakukan
        </h3>
        {result.recommendations.length === 0 ? (
          <p className="mt-2 text-sm text-slate-600">Tidak ada rekomendasi tambahan.</p>
        ) : (
          <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-slate-700">
            {result.recommendations.map((recommendation, index) => (
              <li key={`${recommendation}-${index}`}>{recommendation}</li>
            ))}
          </ol>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <IndicatorList indicators={result.indicators} />
      </section>

      {result.email && <EmailDetailsCard email={result.email} />}

      <ExtractedUrlList urls={result.extracted_urls} />

      {result.verdict === "safe" && (
        <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          Hasil aman bukan jaminan mutlak. Tetap waspada terhadap permintaan data
          pribadi, OTP, atau pembayaran.
        </p>
      )}
    </article>
  );
}
