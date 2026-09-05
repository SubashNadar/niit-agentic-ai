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
    badge: "border-good text-good hover:bg-good-soft",
    dot: "bg-good",
    label: "Confirmed",
  },
  unverified: {
    badge: "border-warn text-warn hover:bg-warn-soft",
    dot: "bg-warn",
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
        className={`inline-flex items-center gap-1 border-2 bg-surface px-2 py-0.5 font-[family-name:var(--font-mono)] text-xs font-medium transition-colors ${style.badge}`}
      >
        <span className={`h-1.5 w-1.5 flex-none ${style.dot}`} />[{index}]{" "}
        {style.label}
      </button>
      {open && (
        <div
          id={popoverId}
          role="tooltip"
          className="absolute left-1/2 top-full z-20 mt-2 w-64 -translate-x-1/2 border-2 border-ink bg-surface p-3 text-xs text-ink-soft"
        >
          <p className="mb-1.5 font-[family-name:var(--font-display)] italic leading-relaxed">
            &ldquo;{claim}&rdquo;
          </p>
          <p className="font-[family-name:var(--font-mono)] text-[10px] text-ink-faint">
            node: {nodeId}
          </p>
        </div>
      )}
    </span>
  );
}
