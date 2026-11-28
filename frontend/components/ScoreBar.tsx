import { VERDICT_STYLE } from "@/lib/format";
import type { Verdict } from "@/lib/types";

type ScoreBarProps = {
  score: number;
  verdict: Verdict;
  /** Tampilkan penanda 0 dan 100 di bawah bar. */
  showScale?: boolean;
};

/** Bar skor risiko 0–100 (kotak, seperti mockup). */
export function ScoreBar({ score, verdict, showScale = false }: ScoreBarProps) {
  const safeScore = Math.max(0, Math.min(100, Math.round(score)));

  return (
    <div className="w-full">
      <div
        className="h-3 w-full border border-neutral-900 bg-neutral-200"
        role="progressbar"
        aria-label={`Skor risiko ${safeScore} dari 100`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={safeScore}
      >
        <div
          className={`h-full ${VERDICT_STYLE[verdict].bar}`}
          style={{ width: `${safeScore}%` }}
        />
      </div>
      {showScale && (
        <div className="mt-1 flex justify-between font-mono text-[10px] text-neutral-500">
          <span>0</span>
          <span>100</span>
        </div>
      )}
    </div>
  );
}
