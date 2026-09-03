const RADIUS = 11;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

interface ContextRingProps {
  /** 0-100 */
  percent: number;
  warn: boolean;
  tokensUsed: number;
  tokenBudget: number;
  exchangeCount: number;
  sourceCount: number;
  uploadCount: number;
}

/**
 * Small circular progress ring showing how much of the session's usable
 * context range has been used, with a hover/focus popover carrying the
 * detail. Percent is derived from `tokensUsed`/`tokenBudget` — an estimate
 * (chars/4) of the actual query/context/answer text size the backend reports
 * per exchange, not a flat per-exchange guess — see ChatWorkspace's
 * MAX_CONTEXT_TOKENS_PER_SESSION.
 */
export function ContextRing({
  percent,
  warn,
  tokensUsed,
  tokenBudget,
  exchangeCount,
  sourceCount,
  uploadCount,
}: ContextRingProps) {
  const clamped = Math.max(0, Math.min(100, percent));
  const offset = CIRCUMFERENCE * (1 - clamped / 100);

  return (
    <div
      className="group relative flex h-[26px] w-[26px] flex-none items-center justify-center"
      tabIndex={0}
      data-testid="context-ring"
    >
      <svg viewBox="0 0 26 26" className="h-[26px] w-[26px] -rotate-90">
        <circle
          cx="13"
          cy="13"
          r={RADIUS}
          fill="none"
          strokeWidth="3"
          className="stroke-border"
        />
        <circle
          cx="13"
          cy="13"
          r={RADIUS}
          fill="none"
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
          className={`transition-[stroke-dashoffset] duration-500 ease-out ${
            warn ? "stroke-warn" : "stroke-accent"
          }`}
        />
      </svg>
      <span
        className={`pointer-events-none absolute inset-0 flex items-center justify-center font-mono text-[7.5px] font-bold ${
          warn ? "text-warn" : "text-ink-soft"
        }`}
      >
        {Math.round(clamped)}
      </span>

      <div
        role="tooltip"
        className="pointer-events-none absolute bottom-[calc(100%+10px)] left-1/2 z-20 w-56 -translate-x-1/2 rounded-lg border border-border bg-surface p-3.5 opacity-0 shadow-lg transition-opacity duration-150 group-hover:pointer-events-auto group-hover:opacity-100 group-focus-visible:pointer-events-auto group-focus-visible:opacity-100"
      >
        <div className="mb-2 flex items-baseline justify-between text-xs font-bold text-ink">
          <span>Session context</span>
          <span className={`font-mono font-semibold ${warn ? "text-warn" : ""}`}>
            {Math.round(clamped)}%
          </span>
        </div>
        <div className="mb-2.5 h-1 overflow-hidden rounded-full border border-border bg-surface-2">
          <div
            className={`h-full rounded-full ${warn ? "bg-warn" : "bg-accent"}`}
            style={{ width: `${clamped}%` }}
          />
        </div>
        <p className="mb-2.5 text-[11px] leading-relaxed text-ink-soft">
          ~{tokensUsed.toLocaleString()} of {tokenBudget.toLocaleString()} context tokens used
          across {exchangeCount} exchange{exchangeCount === 1 ? "" : "s"} this session. Past this
          range, answers are asked to start fresh so retrieval quality holds up.
        </p>
        <ul className="flex flex-col gap-1 border-t border-border pt-2.5 text-[11px] text-ink-soft">
          <li>
            {sourceCount} source{sourceCount === 1 ? "" : "s"} cited across this session
          </li>
          <li>
            {uploadCount} paper{uploadCount === 1 ? "" : "s"} attached &middot; carries over on
            handover
          </li>
        </ul>
      </div>
    </div>
  );
}
