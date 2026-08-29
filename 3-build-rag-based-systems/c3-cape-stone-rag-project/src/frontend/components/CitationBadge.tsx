"use client";

import { useId, useState } from "react";
import type { CitationStatus } from "@/lib/types";

interface CitationBadgeProps {
  index: number;
  claim: string;
  nodeId: string;
  status: CitationStatus;
}

const STATUS_STYLES: Record<
  CitationStatus,
  { badge: string; dot: string; label: string }
> = {
  confirmed: {
    badge:
      "bg-emerald-50 text-emerald-700 ring-emerald-600/20 hover:bg-emerald-100 dark:bg-emerald-950/50 dark:text-emerald-400 dark:ring-emerald-500/30 dark:hover:bg-emerald-950",
    dot: "bg-emerald-500",
    label: "Confirmed",
  },
  unverified: {
    badge:
      "bg-amber-50 text-amber-700 ring-amber-600/20 hover:bg-amber-100 dark:bg-amber-950/50 dark:text-amber-400 dark:ring-amber-500/30 dark:hover:bg-amber-950",
    dot: "bg-amber-500",
    label: "Unverified",
  },
};

/**
 * A small clickable/hoverable badge representing one verified citation claim.
 * Shows confirmed/unverified status via color + icon, and reveals the full
 * claim text and source node id in a popover on hover or click (for touch
 * devices without hover).
 */
export function CitationBadge({
  index,
  claim,
  nodeId,
  status,
}: CitationBadgeProps) {
  const [open, setOpen] = useState(false);
  const popoverId = useId();
  const style = STATUS_STYLES[status];

  return (
    <span className="relative inline-block">
      <button
        type="button"
        aria-describedby={popoverId}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset transition-colors ${style.badge}`}
      >
        <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />[{index}]{" "}
        {style.label}
      </button>
      {open && (
        <div
          id={popoverId}
          role="tooltip"
          className="absolute left-1/2 top-full z-20 mt-2 w-64 -translate-x-1/2 rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700 shadow-lg dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <p className="mb-1.5 leading-relaxed">&ldquo;{claim}&rdquo;</p>
          <p className="font-mono text-[10px] text-slate-400 dark:text-slate-500">
            node: {nodeId}
          </p>
        </div>
      )}
    </span>
  );
}
