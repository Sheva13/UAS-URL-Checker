// Klien API tunggal untuk seluruh halaman (T5.1).
// Semua request lewat modul ini agar penanganan error konsisten.

import type {
  ScanListResponse,
  ScanResult,
  ScanType,
  StatsResponse,
  Verdict,
} from "./types";

const DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1";

/** Base URL tanpa garis miring di akhir. */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || DEFAULT_API_BASE_URL
).replace(/\/+$/, "");

/** Error terstruktur dari API (atau kegagalan jaringan). */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: unknown;

  constructor(code: string, message: string, status: number, details: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

type ErrorPayload = {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
  };
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      cache: "no-store",
      ...init,
    });
  } catch {
    throw new ApiError(
      "network_error",
      "Server tidak dapat dihubungi. Pastikan backend berjalan, lalu coba lagi.",
      0,
    );
  }

  // DELETE mengembalikan 204 tanpa body.
  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const body: unknown = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : null;

  if (!response.ok) {
    const payload = body as ErrorPayload | null;
    throw new ApiError(
      payload?.error?.code ?? "http_error",
      payload?.error?.message ?? `Permintaan gagal (HTTP ${response.status}).`,
      response.status,
      payload?.error?.details ?? null,
    );
  }

  return body as T;
}

function jsonInit(method: "POST" | "DELETE", body?: unknown): RequestInit {
  return {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  };
}

/** POST /analyze/url */
export function analyzeUrl(url: string): Promise<ScanResult> {
  return request<ScanResult>("/analyze/url", jsonInit("POST", { url }));
}

/** POST /analyze/message */
export function analyzeMessage(text: string): Promise<ScanResult> {
  return request<ScanResult>("/analyze/message", jsonInit("POST", { text }));
}

/** POST /analyze/email (multipart/form-data) */
export function analyzeEmail(file: File): Promise<ScanResult> {
  const form = new FormData();
  form.append("file", file);
  return request<ScanResult>("/analyze/email", { method: "POST", body: form });
}

export type ScanListParams = {
  limit?: number;
  offset?: number;
  type?: ScanType;
  verdict?: Verdict;
  q?: string;
};

/** GET /scans */
export function listScans(params: ScanListParams = {}): Promise<ScanListResponse> {
  const search = new URLSearchParams();

  if (params.limit !== undefined) search.set("limit", String(params.limit));
  if (params.offset !== undefined) search.set("offset", String(params.offset));
  if (params.type) search.set("type", params.type);
  if (params.verdict) search.set("verdict", params.verdict);
  if (params.q) search.set("q", params.q);

  const query = search.toString();
  return request<ScanListResponse>(`/scans${query ? `?${query}` : ""}`);
}

/** GET /scans/{id} */
export function getScan(id: string): Promise<ScanResult> {
  return request<ScanResult>(`/scans/${encodeURIComponent(id)}`);
}

/** DELETE /scans/{id} */
export async function deleteScan(id: string): Promise<void> {
  await request<void>(`/scans/${encodeURIComponent(id)}`, { method: "DELETE" });
}

/** URL unduhan JSON untuk satu scan. */
export function scanExportUrl(id: string): string {
  return `${API_BASE_URL}/scans/${encodeURIComponent(id)}/export?format=json`;
}

/** GET /stats */
export function getStats(): Promise<StatsResponse> {
  return request<StatsResponse>("/stats");
}
