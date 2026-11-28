import { VERDICT_ICON, VERDICT_LABEL, VERDICT_STYLE } from "@/lib/format";
import type { Verdict } from "@/lib/types";

type VerdictBadgeProps = {
  verdict: Verdict;
  score?: number;
  /** `solid` = badge kotak hitam; `inline` = titik + teks untuk tabel. */
  variant?: "solid" | "inline";
  className?: string;
};

/** Verdict: selalu titik warna + ikon + teks (tidak mengandalkan warna saja). */
export function VerdictBadge({
  verdict,
  score,
  variant = "solid",
  className = "",
}: VerdictBadgeProps) {
  const dot = <span aria-hidden="true" className={`h-2 w-2 shrink-0 rounded-full ${VERDICT_STYLE[verdict].dot}`} />;
  const icon = (
    <span aria-hidden="true" className="text-[10px] leading-none">
      {VERDICT_ICON[verdict]}
    </span>
  );

  if (variant === "inline") {
    return (
      <span
        className={`inline-flex items-center gap-1.5 font-mono text-xs font-semibold uppercase tracking-[0.04em] text-neutral-800 ${className}`}
      >
        {dot}
        {VERDICT_LABEL[verdict]}
      </span>
    );
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 border border-neutral-900 bg-neutral-900 px-2.5 py-1 font-mono text-[11px] font-bold uppercase tracking-[0.1em] text-white ${className}`}
    >
      {dot}
      {icon}
      <span>{VERDICT_LABEL[verdict]}</span>
      {typeof score === "number" && (
        <span className="font-normal text-neutral-300">· {score}/100</span>
      )}
    </span>
  );
}
