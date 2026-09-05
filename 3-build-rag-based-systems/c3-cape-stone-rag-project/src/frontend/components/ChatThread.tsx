import type { Exchange } from "@/lib/chat-session";
import type { Route, AnswerMode } from "@/lib/types";
import { PipelineTraceFeed } from "./PipelineTraceFeed";
import { SourceCard } from "./SourceCard";
import { CitationBadge } from "./CitationBadge";

const ANSWER_MODE_LABEL: Record<AnswerMode, string> = {
  full_ai: "AI-powered",
  fallback: "Standard",
};

const ANSWER_MODE_STYLES: Record<AnswerMode, string> = {
  full_ai: "border-good text-good",
  fallback: "border-ink-faint text-ink-soft",
};

const ROUTE_STYLES: Record<Route, string> = {
  RAG: "border-route-rag text-route-rag",
  SQL: "border-route-sql text-route-sql",
  HYBRID: "border-route-hybrid text-route-hybrid",
  CLARIFY: "border-route-clarify text-route-clarify",
};

const ROUTE_DOT: Record<Route, string> = {
  RAG: "bg-route-rag",
  SQL: "bg-route-sql",
  HYBRID: "bg-route-hybrid",
  CLARIFY: "bg-route-clarify",
};

function ExchangeBubbles({ exchange }: { exchange: Exchange }) {
  const isStreaming = exchange.status === "streaming";
  const hasFlags = exchange.guardrailFlags.length > 0;
  const unverifiedCount = exchange.citations.filter(
    (c) => c.status === "unverified",
  ).length;

  return (
    <div className="flex flex-col gap-4" data-testid="exchange">
      {/* User message, styled as a masthead-style pull statement rather than a chat bubble */}
      <div className="flex max-w-[85%] flex-col items-end gap-1 self-end">
        <span className="font-[family-name:var(--font-mono)] text-[10px] uppercase tracking-[0.2em] text-ink-faint">
          You asked
        </span>
        <p className="border-b-2 border-ink pb-2 text-right font-[family-name:var(--font-display)] text-xl italic leading-snug text-ink">
          &ldquo;{exchange.query}&rdquo;
        </p>
      </div>

      {exchange.status === "error" ? (
        <div role="alert" className="max-w-[92%] border-2 border-bad bg-bad-soft p-4 text-sm text-bad">
          <p className="font-[family-name:var(--font-mono)] text-[11px] font-bold uppercase tracking-widest">
            Request failed
          </p>
          <p className="mt-1">{exchange.errorMessage}</p>
        </div>
      ) : (
        <div className="flex min-w-0 max-w-[94%] flex-col gap-3">
          {exchange.route && (
            <span
              data-testid="routing-badge"
              className={`inline-flex w-fit items-center gap-2 border-2 px-3 py-1 font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest ${ROUTE_STYLES[exchange.route]}`}
            >
              <span className={`h-1.5 w-1.5 flex-none ${ROUTE_DOT[exchange.route]}`} />
              {exchange.route}
              {exchange.confidence !== null && (
                <span className="opacity-70">{Math.round(exchange.confidence * 100)}%</span>
              )}
            </span>
          )}

          <PipelineTraceFeed
            entries={exchange.trace}
            settled={exchange.status !== "streaming"}
          />

          {exchange.sources.length > 0 && (
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {exchange.sources.map((s, i) => (
                <SourceCard key={`${s.paper_id}-${i}`} source={s} />
              ))}
            </div>
          )}

          {(exchange.answer.length > 0 || isStreaming) && (
            <div className="relative overflow-hidden border-l-4 border-ink bg-surface p-5 pl-6">
              <span
                aria-hidden="true"
                className="pointer-events-none absolute -left-1 -top-6 select-none font-[family-name:var(--font-display)] text-8xl italic text-accent/10"
              >
                &ldquo;
              </span>
              {exchange.answerMode && (
                <div className="relative mb-3 flex justify-end">
                  <span
                    data-testid="answer-mode-badge"
                    className={`border px-2 py-0.5 font-[family-name:var(--font-mono)] text-[10px] font-bold uppercase tracking-widest ${ANSWER_MODE_STYLES[exchange.answerMode]}`}
                  >
                    {ANSWER_MODE_LABEL[exchange.answerMode]}
                  </span>
                </div>
              )}
              <p className="relative whitespace-pre-wrap text-[15px] leading-relaxed text-ink">
                {exchange.answer}
                {isStreaming && exchange.answer.length > 0 && (
                  <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-accent align-text-bottom" />
                )}
              </p>
            </div>
          )}

          {exchange.citations.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {exchange.citations.map((c, i) => (
                <CitationBadge
                  key={`${c.nodeId}-${i}`}
                  index={i + 1}
                  claim={c.claim}
                  nodeId={c.nodeId}
                  status={c.status}
                />
              ))}
            </div>
          )}

          {(exchange.citations.length > 0 || hasFlags) && (
            <div className={`border-2 p-3 text-xs ${hasFlags ? "border-warn bg-warn-soft" : "border-good bg-good-soft"}`}>
              <div className="flex items-center justify-between">
                <span
                  className={`font-[family-name:var(--font-mono)] font-bold uppercase tracking-wide ${hasFlags ? "text-warn" : "text-good"}`}
                >
                  {hasFlags
                    ? `${exchange.guardrailFlags.length} guardrail flag${exchange.guardrailFlags.length === 1 ? "" : "s"} raised`
                    : "All guardrail checks passed"}
                </span>
                {unverifiedCount > 0 && (
                  <span className="font-[family-name:var(--font-mono)] text-warn">
                    {unverifiedCount} unverified
                  </span>
                )}
              </div>
            </div>
          )}

          {exchange.finalConfidence !== null && (
            <div data-testid="final-confidence" className="flex max-w-xs items-center gap-3">
              <span className="font-[family-name:var(--font-mono)] text-2xl font-bold text-ink">
                {Math.round(exchange.finalConfidence * 100)}
                <span className="text-sm text-ink-faint">%</span>
              </span>
              <div className="flex-1">
                <span className="font-[family-name:var(--font-mono)] text-[10px] font-semibold uppercase tracking-[0.2em] text-ink-faint">
                  Final confidence
                </span>
                <div className="mt-1 h-2 border border-ink bg-surface">
                  <div
                    className={`h-full ${
                      exchange.finalConfidence >= 0.7
                        ? "bg-good"
                        : exchange.finalConfidence >= 0.4
                          ? "bg-warn"
                          : "bg-bad"
                    }`}
                    style={{ width: `${Math.round(exchange.finalConfidence * 100)}%` }}
                  />
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/** The scrolling conversation thread: one pair of bubbles per exchange, each
 * assistant message carrying its own live pipeline trace, sources, answer,
 * and citations — the "conversation thread" interaction model chosen after
 * comparing it against a focus-ask bar and a workspace-with-history layout. */
export function ChatThread({ exchanges }: { exchanges: Exchange[] }) {
  if (exchanges.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-3 px-6 py-16 text-center">
        <span className="font-[family-name:var(--font-display)] text-5xl italic text-accent/25">
          &ldquo;
        </span>
        <p className="max-w-sm font-[family-name:var(--font-display)] text-lg italic leading-snug text-ink-soft">
          Ask a question about the corpus below to get started.
        </p>
        <p className="max-w-xs font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-widest text-ink-faint">
          Routing · Retrieval · Citation checks — shown live
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col gap-6 overflow-y-auto px-4 py-5 sm:px-6">
      {exchanges.map((exchange) => (
        <ExchangeBubbles key={exchange.id} exchange={exchange} />
      ))}
    </div>
  );
}
