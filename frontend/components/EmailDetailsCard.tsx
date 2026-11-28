import { formatBytes } from "@/lib/format";
import type { EmailDetails } from "@/lib/types";

type EmailDetailsCardProps = {
  email: EmailDetails;
};

const DANGEROUS_EXTENSIONS = new Set([
  ".exe",
  ".scr",
  ".js",
  ".vbs",
  ".bat",
  ".apk",
  ".iso",
  ".html",
  ".htm",
  ".lnk",
  ".docm",
  ".xlsm",
]);

function authTone(value: string): string {
  const normalized = value.toLowerCase();
  if (normalized === "pass") return "border-emerald-200 bg-emerald-50 text-emerald-800";
  if (normalized === "fail" || normalized === "softfail") {
    return "border-rose-200 bg-rose-50 text-rose-800";
  }
  return "border-slate-200 bg-slate-100 text-slate-700";
}

function AuthBadge({ label, value }: { label: string; value: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-semibold ${authTone(value)}`}
    >
      <span className="uppercase">{label}</span>
      <span aria-hidden="true">·</span>
      <span>{value}</span>
    </span>
  );
}

function DetailRow({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 break-all text-sm text-slate-800">
        {value && value.length > 0 ? value : "—"}
      </dd>
    </div>
  );
}

/**
 * Detail email: pengirim, hasil autentikasi, link, dan metadata lampiran.
 * Link sengaja TIDAK dibuat bisa diklik (keamanan); isi lampiran tidak dibuka.
 */
export function EmailDetailsCard({ email }: EmailDetailsCardProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h3 className="text-base font-semibold text-slate-900">Detail email</h3>

      <dl className="mt-3 grid gap-3 sm:grid-cols-2">
        <DetailRow label="Dari" value={email.from} />
        <DetailRow label="Subjek" value={email.subject} />
        <DetailRow label="Domain pengirim" value={email.from_domain} />
        <DetailRow label="Domain Reply-To" value={email.reply_to_domain} />
        <DetailRow label="Domain Return-Path" value={email.return_path_domain} />
        <DetailRow label="Jumlah hop Received" value={String(email.received_hops)} />
      </dl>

      <div className="mt-4">
        <h4 className="text-xs uppercase tracking-wide text-slate-500">
          Autentikasi pengirim
        </h4>
        <div className="mt-1.5 flex flex-wrap gap-2">
          <AuthBadge label="SPF" value={email.auth.spf} />
          <AuthBadge label="DKIM" value={email.auth.dkim} />
          <AuthBadge label="DMARC" value={email.auth.dmarc} />
        </div>
      </div>

      <div className="mt-5">
        <h4 className="text-xs uppercase tracking-wide text-slate-500">
          Link di isi email ({email.links.length})
        </h4>
        {email.links.length === 0 ? (
          <p className="mt-1.5 text-sm text-slate-600">Tidak ada link yang ditemukan.</p>
        ) : (
          <ul className="mt-1.5 space-y-2">
            {email.links.map((link, index) => (
              <li
                key={`${link.href}-${index}`}
                className="rounded-lg border border-slate-200 p-2.5"
              >
                {link.mismatch && (
                  <p className="mb-1 text-xs font-semibold text-rose-700">
                    ⚠ Teks link berbeda dengan tujuan sebenarnya
                  </p>
                )}
                {link.text && (
                  <p className="text-sm text-slate-700">
                    Teks: <span className="font-medium">{link.text}</span>
                  </p>
                )}
                <p className="break-all text-sm text-slate-600">
                  Tujuan: <code className="rounded bg-slate-100 px-1 py-0.5">{link.href}</code>
                </p>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2 text-xs text-slate-500">
          Link tidak dibuat bisa diklik untuk mencegah kunjungan tanpa sengaja.
        </p>
      </div>

      <div className="mt-5">
        <h4 className="text-xs uppercase tracking-wide text-slate-500">
          Lampiran ({email.attachments.length})
        </h4>
        {email.attachments.length === 0 ? (
          <p className="mt-1.5 text-sm text-slate-600">Tidak ada lampiran.</p>
        ) : (
          <ul className="mt-1.5 space-y-2">
            {email.attachments.map((attachment, index) => {
              const dangerous = DANGEROUS_EXTENSIONS.has(
                attachment.extension.toLowerCase(),
              );

              return (
                <li
                  key={`${attachment.filename}-${index}`}
                  className="rounded-lg border border-slate-200 p-2.5"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="break-all text-sm font-medium text-slate-800">
                      {attachment.filename}
                    </span>
                    {dangerous && (
                      <span className="rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-xs font-semibold text-rose-800">
                        Ekstensi berbahaya
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    {attachment.extension || "tanpa ekstensi"} ·{" "}
                    {formatBytes(attachment.size)}
                  </p>
                  <p className="mt-0.5 break-all text-xs text-slate-500">
                    SHA-256: <code>{attachment.sha256}</code>
                  </p>
                </li>
              );
            })}
          </ul>
        )}
        <p className="mt-2 text-xs text-slate-500">
          Lampiran tidak dibuka atau dijalankan — hanya metadata yang ditampilkan.
        </p>
      </div>
    </section>
  );
}
