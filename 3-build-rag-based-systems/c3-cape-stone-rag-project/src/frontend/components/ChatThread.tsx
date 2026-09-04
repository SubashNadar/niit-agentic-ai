import { Bot, User } from "lucide-react";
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
  full_ai: "bg-good-soft text-good",
  fallback: "bg-surface-2 text-ink-soft",
};

const ROUTE_STYLES: Record<Route, string> = {
  RAG: "bg-route-rag-soft text-route-rag",
  SQL: "bg-route-sql-soft text-route-sql",
  HYBRID: "bg-route-hybrid-soft text-route-hybrid",
  CLARIFY: "bg-route-clarify-soft text-route-clarify",
};

function ExchangeBubbles({ exchange }: { exchange: Exchange }) {
  const isStreaming = exchange.status === "streaming";
  const hasFlags = exchange.guardrailFlags.length > 0;
  const unverifiedCount = exchange.citations.filter(
    (c) => c.status === "unverified",
  ).length;

  return (
    <div className="flex flex-col gap-3" data-testid="exchange">
      {/* User message */}
      <div className="flex max-w-[85%] items-start gap-2.5 self-end flex-row-reverse">
        <span className="mt-0.5 flex h-6 w-6 flex-none items-center justify-center rounded-full bg-surface-2 text-ink-soft">
          <User aria-hidden="true" className="h-3.5 w-3.5" />
        </span>
        <p className="rounded-lg rounded-tr-sm bg-accent px-3.5 py-2.5 text-sm text-accent-ink">
          {exchange.query}
        </p>
      </div>

      {exchange.status === "error" ? (
        <div
          role="alert"
          className="ml-8.5 max-w-[85%] rounded-lg rounded-tl-sm border border-bad/30 bg-bad-soft p-4 text-sm text-bad"
        >
          <p className="font-medium">Request failed</p>
          <p className="mt-1">{exchange.errorMessage}</p>
        </div>
      ) : (
        <div className="flex max-w-[92%] items-start gap-2.5">
          <span className="mt-0.5 flex h-6 w-6 flex-none items-center justify-center rounded-full bg-accent text-accent-ink">
            <Bot aria-hidden="true" className="h-3.5 w-3.5" />
          </span>
          <div className="flex min-w-0 flex-1 flex-col gap-3">
            {exchange.route && (
              <span
                data-testid="routing-badge"
                className={`inline-flex w-fit items-center gap-1.5 rounded-md px-3 py-1 font-mono text-xs font-semibold ${ROUTE_STYLES[exchange.route]}`}
              >
                {exchange.route}
                {exchange.confidence !== null && (
                  <span className="opacity-75">
                    {Math.round(exchange.confidence * 100)}%
                  </span>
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
              <div className="rounded-lg rounded-tl-sm border border-l-4 border-border border-l-accent bg-surface p-4">
                {exchange.answerMode && (
                  <div className="mb-2 flex justify-end">
                    <span
                      data-testid="answer-mode-badge"
                      className={`rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold ${ANSWER_MODE_STYLES[exchange.answerMode]}`}
                    >
                      {ANSWER_MODE_LABEL[exchange.answerMode]}
                    </span>
                  </div>
                )}
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink">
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
              <div
                className={`rounded-md border p-3 text-xs ${
                  hasFlags ? "border-warn/30 bg-warn-soft" : "border-good/30 bg-good-soft"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className={`font-medium ${hasFlags ? "text-warn" : "text-good"}`}>
                    {hasFlags
                      ? `${exchange.guardrailFlags.length} guardrail flag${exchange.guardrailFlags.length === 1 ? "" : "s"} raised`
                      : "All guardrail checks passed"}
                  </span>
                  {unverifiedCount > 0 && (
                    <span className="text-warn">{unverifiedCount} unverified</span>
                  )}
                </div>
              </div>
            )}

            {exchange.finalConfidence !== null && (
              <div data-testid="final-confidence" className="max-w-xs">
                <div className="mb-1 flex items-center justify-between text-[11px]">
                  <span className="font-semibold uppercase tracking-wide text-ink-faint">
                    Final confidence
                  </span>
                  <span className="font-medium text-ink-soft">
                    {Math.round(exchange.finalConfidence * 100)}%
                  </span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-surface-2">
                  <div
                    className={`h-full rounded-full transition-all ${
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
            )}
          </div>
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
      <div className="flex flex-1 items-center justify-center px-6 py-16 text-center">
        <p className="max-w-sm text-sm text-ink-faint">
          Ask a question about the corpus below to get started. Every answer
          streams live, with its routing decision, retrieval, and citation
          checks shown as they happen.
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
