import type { Scores } from "@/lib/types";

type ScoreBreakdownProps = {
  scores: Scores;
  riskScore: number;
};

function formatComponent(value: number | null): string {
  return value === null ? "Tidak tersedia" : `${Math.round(value)}/100`;
}

/**
 * Ringkasan komponen skor yang tersedia saat ini: rule + intel.
 * Komponen yang tidak tersedia tidak dihitung (bobot dinormalisasi ulang).
 */
export function ScoreBreakdown({ scores, riskScore }: ScoreBreakdownProps) {
  const components = [
    { label: "Rule", value: scores.rule },
    { label: "Intel", value: scores.intel },
  ];

  return (
    <div>
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {components.map((component) => (
          <div key={component.label} className="border border-neutral-300 bg-white px-3 py-2">
            <dt className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-neutral-500">
              {component.label}
            </dt>
            <dd className="mt-1 font-mono text-sm font-bold text-neutral-900">
              {formatComponent(component.value)}
            </dd>
          </div>
        ))}
        <div className="border border-neutral-900 bg-neutral-900 px-3 py-2 text-white">
          <dt className="font-mono text-[10px] font-semibold uppercase tracking-[0.12em] text-neutral-300">
            Skor akhir
          </dt>
          <dd className="mt-1 font-mono text-sm font-bold">{riskScore}/100</dd>
        </div>
      </dl>
      <p className="mt-3 text-xs text-neutral-500">
        Komponen yang tidak tersedia tidak dihitung; bobot komponen yang tersedia
        dinormalisasi ulang.
      </p>
    </div>
  );
}
