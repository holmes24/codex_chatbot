import { AlertTriangle, FlaskConical } from "lucide-react";
import type { ReactNode } from "react";

/** Shown when data comes from the local mock of the department APIs (DEPARTMENT_API_MODE=mock). */
export function TestDataTag({ show = true, className = "" }: { show?: boolean; className?: string }) {
  if (!show) return null;
  return (
    <span title="Sample data from the local mock of the department APIs - not a real department record"
      className={`chip bg-violet-50 text-violet-700 ring-1 ring-violet-200 ${className}`}>
      <FlaskConical className="size-3" /> TEST DATA
    </span>
  );
}

export function Unavailable({ reason, feature }: { reason?: string; feature?: string }) {
  return (
    <div className="flex gap-3 rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-sm">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-600" />
      <div>
        <p className="font-semibold text-amber-900">{feature ? `${feature} unavailable` : "Not available right now"}</p>
        <p className="text-amber-800">{reason}</p>
      </div>
    </div>
  );
}

export function Field({ label, value }: { label: string; value?: ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-ink-300">{label}</p>
      <p className="truncate text-sm font-medium text-ink-900">{value || <span className="text-ink-300">Not available</span>}</p>
    </div>
  );
}

export function fmtDate(v?: string | null, withTime = false) {
  if (!v) return "-";
  const d = new Date(v);
  if (isNaN(d.getTime())) return v;
  return d.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}) });
}
