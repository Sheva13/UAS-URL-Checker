"use client";

import { useMemo, useState } from "react";

import { SEVERITY_LABEL, SEVERITY_ORDER, SEVERITY_STYLE } from "@/lib/format";
import { sectionLabel } from "@/lib/ui";
import type { Indicator } from "@/lib/types";

type IndicatorListProps = {
  indicators: Indicator[];
};

type Filter = "all" | "high";

/** Daftar indikator + filter severity (semua / tinggi ke atas). */
export function IndicatorList({ indicators }: IndicatorListProps) {
  const [filter, setFilter] = useState<Filter>("all");

  const visible = useMemo(() => {
    const filtered =
      filter === "high"
        ? indicators.filter((item) => SEVERITY_ORDER[item.severity] >= 3)
        : indicators;

    return [...filtered].sort(
      (a, b) =>
        SEVERITY_ORDER[b.severity] - SEVERITY_ORDER[a.severity] || b.weight - a.weight,
    );
  }, [indicators, filter]);

  const highCount = indicators.filter((item) => SEVERITY_ORDER[item.severity] >= 3).length;

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className={sectionLabel}>Indikator ({indicators.length})</h3>
        <div className="flex gap-1" role="group" aria-label="Filter severity indikator">
          <button
            type="button"
            onClick={() => setFilter("all")}
            aria-pressed={filter === "all"}
            className={`rounded-none border px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-[0.08em] ${
              filter === "all"
                ? "border-neutral-900 bg-neutral-900 text-white"
                : "border-neutral-400 bg-white text-neutral-700 hover:bg-neutral-100"
            }`}
          >
            Semua
          </button>
          <button
            type="button"
            onClick={() => setFilter("high")}
            aria-pressed={filter === "high"}
            className={`rounded-none border px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-[0.08em] ${
              filter === "high"
                ? "border-neutral-900 bg-neutral-900 text-white"
                : "border-neutral-400 bg-white text-neutral-700 hover:bg-neutral-100"
            }`}
          >
            Tinggi ke atas ({highCount})
          </button>
        </div>
      </div>

      {visible.length === 0 ? (
        <p className="mt-3 border border-dashed border-neutral-400 p-4 text-sm text-neutral-600">
          {indicators.length === 0
            ? "Tidak ada indikator yang mencurigakan."
            : "Tidak ada indikator dengan severity tinggi."}
        </p>
      ) : (
        <ul className="mt-3 divide-y divide-neutral-200 border-y border-neutral-300">
          {visible.map((indicator, index) => {
            const style = SEVERITY_STYLE[indicator.severity];

            return (
              <li key={`${indicator.id}-${index}`} className="py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`inline-flex items-center gap-1 border px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-[0.06em] ${style.badge}`}
                  >
                    <span aria-hidden="true">{style.icon}</span>
                    {SEVERITY_LABEL[indicator.severity]}
                  </span>
                  <code className="font-mono text-[11px] text-neutral-500">{indicator.id}</code>
                  <span className="ml-auto font-mono text-sm font-bold text-neutral-900">
                    +{indicator.weight}
                  </span>
                </div>
                <p className="mt-1.5 font-medium text-neutral-900">{indicator.title}</p>
                <p className="mt-0.5 text-sm text-neutral-600">{indicator.description}</p>
                {indicator.evidence && (
                  <p className="mt-1.5 text-xs text-neutral-500">
                    Bukti:{" "}
                    <code className="break-all border border-neutral-300 bg-neutral-50 px-1 py-0.5 font-mono text-[11px]">
                      {indicator.evidence}
                    </code>
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
