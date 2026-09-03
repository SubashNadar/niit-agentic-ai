import type { ReactNode } from "react";

export type TraceIcon = "route" | "search" | "write" | "verify" | "check";
export type TraceTone = "neutral" | "warn";

export interface TraceEntry {
  id: string;
  icon: TraceIcon;
  label: string;
  detail: string;
  elapsedMs: number;
  tone?: TraceTone;
}

const ICONS: Record<TraceIcon, ReactNode> = {
  route: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
      <path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  ),
  search: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
      <circle cx="11" cy="11" r="6" />
      <path d="M20 20l-4.3-4.3" />
    </svg>
  ),
  write: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
      <path d="M4 20l1-4L16 5l3 3L8 19l-4 1z" />
    </svg>
  ),
  verify: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
      <path d="M12 3l7 3v5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3z" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
      <path d="M4 10l4 4 8-8" />
    </svg>
  ),
};

function formatElapsed(ms: number): string {
  return `${(ms / 1000).toFixed(1)}s`;
}

/**
 * Live, timestamped feed of pipeline events — one line per real SSE event, oldest
 * first, nothing collapses away. Design approach "B" from the four options explored
 * in the "Show Your Work" comparison; chosen because ResearchHub's whole pitch is
 * watching retrieval and citation-checking happen, not just reading a final answer.
 */
export function PipelineTraceFeed({
  entries,
  settled,
}: {
  entries: TraceEntry[];
  settled: boolean;
}) {
  if (entries.length === 0) return null;

  return (
    <div
      data-testid="pipeline-trace-feed"
      className="flex flex-col border-l-2 border-border pl-3.5"
    >
      {entries.map((entry, i) => {
        const isLast = i === entries.length - 1;
        const isActive = isLast && !settled;
        const isWarn = entry.tone === "warn";
        return (
          <div
            key={entry.id}
            className="relative flex items-start gap-2 py-1 text-[13px]"
          >
            <span
              className={`absolute -left-[19px] top-[11px] h-1.5 w-1.5 rounded-full ${
                isActive
                  ? "bg-accent ring-[3px] ring-accent-soft"
                  : isWarn
                    ? "bg-warn"
                    : "bg-good"
              }`}
            />
            <span
              className={`mt-px h-[15px] w-[15px] flex-none ${
                isActive ? "text-accent" : isWarn ? "text-warn" : "text-good"
              }`}
            >
              {ICONS[entry.icon]}
            </span>
            <span className="flex-1 text-ink-soft">
              <span className="font-medium text-ink">{entry.label}</span>
              {" · "}
              <span className="text-ink-faint">{entry.detail}</span>
            </span>
            <span className="mt-0.5 flex-none font-mono text-[10.5px] text-ink-faint">
              {formatElapsed(entry.elapsedMs)}
            </span>
          </div>
        );
      })}
    </div>
  );
}
