// Label & format tampilan (Bahasa Indonesia).

import type { ScanType, Severity, Verdict } from "./types";

export const VERDICT_LABEL: Record<Verdict, string> = {
  safe: "Aman",
  suspicious: "Mencurigakan",
  phishing: "Phishing",
};

export const TYPE_LABEL: Record<ScanType, string> = {
  url: "URL",
  email: "Email",
  message: "Pesan",
};

export const SEVERITY_LABEL: Record<Severity, string> = {
  info: "Info",
  low: "Rendah",
  medium: "Sedang",
  high: "Tinggi",
  critical: "Kritis",
};

/** Urutan severity untuk pengurutan & filter. */
export const SEVERITY_ORDER: Record<Severity, number> = {
  info: 0,
  low: 1,
  medium: 2,
  high: 3,
  critical: 4,
};

/** Gaya Tailwind per verdict (dipakai badge, bar, dan tabel). */
export const VERDICT_STYLE: Record<
  Verdict,
  { badge: string; bar: string; dot: string }
> = {
  safe: {
    badge: "border-emerald-200 bg-emerald-50 text-emerald-800",
    bar: "bg-emerald-500",
    dot: "bg-emerald-500",
  },
  suspicious: {
    badge: "border-amber-200 bg-amber-50 text-amber-800",
    bar: "bg-amber-500",
    dot: "bg-amber-500",
  },
  phishing: {
    badge: "border-rose-200 bg-rose-50 text-rose-800",
    bar: "bg-rose-500",
    dot: "bg-rose-500",
  },
};

/** Ikon teks (bukan warna saja) agar tetap terbaca tanpa warna. */
export const VERDICT_ICON: Record<Verdict, string> = {
  safe: "✓",
  suspicious: "!",
  phishing: "✕",
};

export const SEVERITY_STYLE: Record<Severity, { badge: string; icon: string }> = {
  info: { badge: "border-slate-200 bg-slate-100 text-slate-700", icon: "i" },
  low: { badge: "border-sky-200 bg-sky-50 text-sky-800", icon: "·" },
  medium: { badge: "border-amber-200 bg-amber-50 text-amber-800", icon: "!" },
  high: { badge: "border-orange-200 bg-orange-50 text-orange-800", icon: "▲" },
  critical: { badge: "border-rose-200 bg-rose-50 text-rose-800", icon: "✕" },
};

const dateTimeFormatter = new Intl.DateTimeFormat("id-ID", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Asia/Jakarta",
});

/** Format ISO-8601 (UTC) -> tanggal & jam lokal Indonesia. */
export function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return dateTimeFormatter.format(date);
}

const timeFormatter = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: "Asia/Jakarta",
});

/** Format ISO-8601 (UTC) -> jam lokal "16:00". */
export function formatTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return timeFormatter.format(date);
}

/** Durasi milidetik -> "1,8 dtk". */
export function formatDuration(ms: number | null): string | null {
  if (ms === null || !Number.isFinite(ms)) return null;
  const seconds = ms / 1000;
  return `${new Intl.NumberFormat("id-ID", { maximumFractionDigits: 1 }).format(seconds)} dtk`;
}

/** Ukuran byte -> "2,0 MB" / "512 B". */
export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "-";
  if (bytes < 1024) return `${bytes} B`;

  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unitIndex = 0;

  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }

  const formatted = new Intl.NumberFormat("id-ID", {
    maximumFractionDigits: 1,
  }).format(value);

  return `${formatted} ${units[unitIndex]}`;
}

/** Potong teks panjang untuk tampilan tabel. */
export function truncate(value: string, maxLength = 80): string {
  if (value.length <= maxLength) return value;
  return `${value.slice(0, maxLength - 1)}…`;
}
