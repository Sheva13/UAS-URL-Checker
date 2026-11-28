import { VerdictBadge } from "./VerdictBadge";

import type { ExtractedUrl } from "@/lib/types";

type ExtractedUrlListProps = {
  urls: ExtractedUrl[];
};

/** URL yang ditemukan di email/pesan beserta skor & verdict-nya. */
export function ExtractedUrlList({ urls }: ExtractedUrlListProps) {
  if (urls.length === 0) return null;

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h3 className="text-base font-semibold text-slate-900">
        URL yang ditemukan ({urls.length})
      </h3>
      <ul className="mt-3 space-y-2">
        {urls.map((item, index) => (
          <li
            key={`${item.url}-${index}`}
            className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 p-2.5"
          >
            <code className="min-w-0 flex-1 break-all text-sm text-slate-700">
              {item.url}
            </code>
            <span className="text-sm font-semibold text-slate-700">
              {item.risk_score}/100
            </span>
            <VerdictBadge verdict={item.verdict} />
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-slate-500">
        URL tidak dibuat bisa diklik untuk mencegah kunjungan tanpa sengaja.
      </p>
    </section>
  );
}
