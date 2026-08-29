"use client";

import { useRef, useState } from "react";
import { ApiError, postQueryStream } from "@/lib/api";
import type {
  Route,
  SSEEvent,
  Source,
  CitationStatus,
} from "@/lib/types";
import { SSEEventLog } from "./SSEEventLog";
import { SourceCard } from "./SourceCard";
import { CitationBadge } from "./CitationBadge";

type StreamStatus = "idle" | "streaming" | "done" | "error";

interface VerifiedCitation {
  claim: string;
  nodeId: string;
  status: CitationStatus;
}

interface GuardrailFlag {
  claim: string;
  status: string;
}

const ROUTE_STYLES: Record<Route, string> = {
  RAG: "bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300",
  SQL: "bg-sky-100 text-sky-700 dark:bg-sky-950 dark:text-sky-300",
  HYBRID:
    "bg-fuchsia-100 text-fuchsia-700 dark:bg-fuchsia-950 dark:text-fuchsia-300",
  CLARIFY:
    "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300",
};

const EXAMPLE_QUERY =
  "Compare attention-efficiency approaches across these papers since 2019.";

/** The main chat / query interface: submits a query to the SSE stream and
 * renders every stage of the pipeline live as typed events arrive. */
export function QueryChat() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<StreamStatus>("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [events, setEvents] = useState<SSEEvent[]>([]);
  const [route, setRoute] = useState<Route | null>(null);
  const [confidence, setConfidence] = useState<number | null>(null);
  const [candidatePapers, setCandidatePapers] = useState<number | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [answer, setAnswer] = useState("");
  const [citations, setCitations] = useState<VerifiedCitation[]>([]);
  const [guardrailFlags, setGuardrailFlags] = useState<GuardrailFlag[]>([]);
  const [finalConfidence, setFinalConfidence] = useState<number | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  function resetState() {
    setEvents([]);
    setRoute(null);
    setConfidence(null);
    setCandidatePapers(null);
    setSources([]);
    setAnswer("");
    setCitations([]);
    setGuardrailFlags([]);
    setFinalConfidence(null);
    setErrorMessage(null);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed || status === "streaming") return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    resetState();
    setStatus("streaming");

    try {
      for await (const event of postQueryStream(
        trimmed,
        undefined,
        controller.signal,
      )) {
        setEvents((prev) => [...prev, event]);

        switch (event.event) {
          case "routing_decision":
            setRoute(event.data.route);
            setConfidence(event.data.confidence);
            break;
          case "retrieval_started":
            setCandidatePapers(event.data.candidate_papers);
            break;
          case "sources_retrieved":
            setSources(event.data.sources);
            break;
          case "token":
            setAnswer((prev) => prev + event.data.text);
            break;
          case "citation_verified":
            setCitations((prev) => [
              ...prev,
              {
                claim: event.data.claim,
                nodeId: event.data.node_id,
                status: event.data.status,
              },
            ]);
            break;
          case "guardrail_flag":
            setGuardrailFlags((prev) => [
              ...prev,
              { claim: event.data.claim, status: event.data.status },
            ]);
            break;
          case "done":
            setFinalConfidence(event.data.final_confidence);
            break;
        }
      }
      setStatus("done");
    } catch (err) {
      if (controller.signal.aborted) return;
      const message =
        err instanceof ApiError
          ? err.message
          : "Could not reach the ResearchHub API. Is the backend running?";
      setErrorMessage(message);
      setStatus("error");
    }
  }

  const isStreaming = status === "streaming";
  const hasFlags = guardrailFlags.length > 0;
  const unverifiedCount = citations.filter(
    (c) => c.status === "unverified",
  ).length;

  return (
    <div className="flex w-full flex-col gap-6">
      <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={EXAMPLE_QUERY}
          disabled={isStreaming}
          aria-label="Research question"
          className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 shadow-sm outline-none transition-colors placeholder:text-slate-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-500"
        />
        <button
          type="submit"
          disabled={isStreaming || query.trim().length === 0}
          className="rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-slate-300 dark:disabled:bg-slate-700"
        >
          {isStreaming ? "Asking..." : "Ask"}
        </button>
      </form>

      {status === "error" && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/40 dark:text-red-300"
        >
          <p className="font-medium">Request failed</p>
          <p className="mt-1 text-red-600 dark:text-red-400">
            {errorMessage}
          </p>
        </div>
      )}

      {status !== "idle" && status !== "error" && (
        <div className="flex flex-col gap-6">
          {/* Routing badge + candidate search status */}
          <div className="flex flex-wrap items-center gap-3">
            {route && (
              <span
                data-testid="routing-badge"
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${ROUTE_STYLES[route]}`}
              >
                {route}
                {confidence !== null && (
                  <span className="opacity-75">
                    {Math.round(confidence * 100)}%
                  </span>
                )}
              </span>
            )}
            {candidatePapers !== null && sources.length === 0 && (
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Searching {candidatePapers} papers...
              </span>
            )}
          </div>

          {/* Source cards */}
          {sources.length > 0 && (
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
                Sources
              </h3>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {sources.map((s) => (
                  <SourceCard key={s.paper_id} source={s} />
                ))}
              </div>
            </div>
          )}

          {/* Streaming answer */}
          {(answer.length > 0 || isStreaming) && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800">
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
                Answer
              </h3>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800 dark:text-slate-100">
                {answer}
                {isStreaming && answer.length > 0 && (
                  <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-indigo-400 align-text-bottom" />
                )}
              </p>
            </div>
          )}

          {/* Citation verification */}
          {citations.length > 0 && (
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
                Citations
              </h3>
              <div className="flex flex-wrap gap-2">
                {citations.map((c, i) => (
                  <CitationBadge
                    key={`${c.nodeId}-${i}`}
                    index={i + 1}
                    claim={c.claim}
                    nodeId={c.nodeId}
                    status={c.status}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Guardrail status strip */}
          {(citations.length > 0 || hasFlags) && (
            <div
              className={`rounded-xl border p-4 text-sm ${
                hasFlags
                  ? "border-amber-200 bg-amber-50 dark:border-amber-900/50 dark:bg-amber-950/30"
                  : "border-emerald-200 bg-emerald-50 dark:border-emerald-900/50 dark:bg-emerald-950/30"
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  className={`font-medium ${
                    hasFlags
                      ? "text-amber-800 dark:text-amber-300"
                      : "text-emerald-800 dark:text-emerald-300"
                  }`}
                >
                  {hasFlags
                    ? `${guardrailFlags.length} guardrail flag${guardrailFlags.length === 1 ? "" : "s"} raised`
                    : "All guardrail checks passed"}
                </span>
                {unverifiedCount > 0 && (
                  <span className="text-xs text-amber-700 dark:text-amber-400">
                    {unverifiedCount} unverified citation
                    {unverifiedCount === 1 ? "" : "s"}
                  </span>
                )}
              </div>
              {hasFlags && (
                <ul className="mt-2 flex flex-col gap-1">
                  {guardrailFlags.map((f, i) => (
                    <li
                      key={i}
                      className="text-xs text-amber-700 dark:text-amber-400"
                    >
                      [{f.status}] &ldquo;{f.claim}&rdquo;
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Aggregate confidence meter */}
          {finalConfidence !== null && (
            <div data-testid="final-confidence">
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
                  Final confidence
                </span>
                <span className="font-medium text-slate-600 dark:text-slate-300">
                  {Math.round(finalConfidence * 100)}%
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-700">
                <div
                  className={`h-full rounded-full transition-all ${
                    finalConfidence >= 0.7
                      ? "bg-emerald-500"
                      : finalConfidence >= 0.4
                        ? "bg-amber-500"
                        : "bg-red-500"
                  }`}
                  style={{ width: `${Math.round(finalConfidence * 100)}%` }}
                />
              </div>
            </div>
          )}

          {/* Pipeline event trace */}
          <details className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-900/50">
            <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Pipeline trace
            </summary>
            <div className="mt-3">
              <SSEEventLog events={events} />
            </div>
          </details>
        </div>
      )}
    </div>
  );
}
