// Tipe data frontend — diselaraskan dengan kontrak `docs/04_API_SPEC.md`
// dan `backend/app/schemas.py`. Jangan ubah bentuk tanpa memperbarui dokumen.

export type Verdict = "safe" | "suspicious" | "phishing";
export type ScanType = "url" | "email" | "message";
export type Severity = "info" | "low" | "medium" | "high" | "critical";

export type Indicator = {
  /** Kode rule, mis. `URL_TYPOSQUAT`. */
  id: string;
  category: string;
  severity: Severity;
  weight: number;
  title: string;
  description: string;
  evidence: string | null;
};

export type Scores = {
  rule: number;
  /** `null` bila komponen tidak tersedia. */
  ml: number | null;
  /** `null` bila pemeriksaan intel tidak dijalankan. */
  intel: number | null;
  llm_adjust: number;
};

export type MlInfo = {
  available: boolean;
  model_version: string | null;
  probability: number | null;
};

export type LlmInfo = {
  enabled: boolean;
  provider: string;
  scam_type: string | null;
  explanation: string | null;
  recommendations: string[];
  error: string | null;
};

export type EmailAuth = {
  spf: string;
  dkim: string;
  dmarc: string;
};

export type EmailLink = {
  text: string | null;
  href: string;
  mismatch: boolean;
};

export type EmailAttachment = {
  filename: string;
  extension: string;
  size: number;
  sha256: string;
};

export type EmailDetails = {
  from: string | null;
  from_domain: string | null;
  reply_to_domain: string | null;
  return_path_domain: string | null;
  subject: string | null;
  auth: EmailAuth;
  received_hops: number;
  links: EmailLink[];
  attachments: EmailAttachment[];
};

export type ExtractedUrl = {
  url: string;
  risk_score: number;
  verdict: Verdict;
};

export type ScanResult = {
  id: string;
  type: ScanType;
  created_at: string;
  input_preview: string;
  target_url: string | null;
  verdict: Verdict;
  risk_score: number;
  scores: Scores;
  indicators: Indicator[];
  ml: MlInfo;
  extracted_urls: ExtractedUrl[];
  llm: LlmInfo;
  recommendations: string[];
  email: EmailDetails | null;
  duration_ms: number | null;
};

export type ScanListItem = {
  id: string;
  type: ScanType;
  verdict: Verdict;
  risk_score: number;
  input_preview: string;
  created_at: string;
};

export type ScanListResponse = {
  total: number;
  items: ScanListItem[];
};

export type StatsResponse = {
  total: number;
  by_verdict: Record<Verdict, number>;
  by_type: Record<ScanType, number>;
};

export type ApiErrorBody = {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
};
