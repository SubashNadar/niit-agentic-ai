"use client";

import { X } from "lucide-react";

interface RagHealthModalProps {
  onClose: () => void;
  status: "checking" | "healthy" | "unreachable";
  backendStatus?: string;
  dbStatus?: string;
}

/** Health-pill detail modal (specs/004-graphite-workspace-redesign gap
 * analysis) — reads GET /health, already fetched by AppShell for the pill
 * itself; this just surfaces the raw fields instead of only a dot color. */
export function RagHealthModal({ onClose, status, backendStatus, dbStatus }: RagHealthModalProps) {
  const rows: [string, string][] = [
    ["Backend", backendStatus ?? "unknown"],
    ["Database", dbStatus ?? "unknown"],
  ];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6"
      onClick={onClose}
      role="dialog"
      aria-label="System health"
    >
      <div
        className="w-full max-w-sm rounded-xl border border-border-strong bg-surface p-5 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-[family-name:var(--font-display)] text-base font-semibold text-ink">
            System health
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-ink-faint hover:bg-surface-2 hover:text-ink"
          >
            <X aria-hidden="true" className="h-4 w-4" />
          </button>
        </div>
        <div className="mb-4 flex items-center gap-2">
          <span
            className={`h-2 w-2 rounded-full ${
              status === "healthy" ? "bg-good" : status === "checking" ? "bg-warn" : "bg-bad"
            }`}
          />
          <span className="text-sm text-ink-soft">
            {status === "healthy"
              ? "Everything is reachable."
              : status === "checking"
                ? "Checking…"
                : "The backend is unreachable."}
          </span>
        </div>
        <dl className="flex flex-col gap-2">
          {rows.map(([label, value]) => (
            <div key={label} className="flex items-center justify-between text-sm">
              <dt className="text-ink-faint">{label}</dt>
              <dd className="font-[family-name:var(--font-mono)] text-ink">{value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  );
}
