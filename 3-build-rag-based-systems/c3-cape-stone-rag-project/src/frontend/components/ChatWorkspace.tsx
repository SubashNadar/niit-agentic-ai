"use client";

import { useEffect, useRef, useState } from "react";
import { Plus, RotateCcw, Send, SlidersHorizontal } from "lucide-react";
import { ApiError, deleteUpload, listUploads, postQueryStream, uploadPaper } from "@/lib/api";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";
import { getSessionId } from "@/lib/session";
import {
  newExchange,
  type ArchivedSession,
  type Exchange,
  type UploadItem,
} from "@/lib/chat-session";
import type { TraceEntry } from "./PipelineTraceFeed";
import type { ConversationMessage } from "@/lib/types";
import { ChatThread } from "./ChatThread";
import { SessionRail } from "./SessionRail";
import { ContextRing } from "./ContextRing";
import { PipelineInspector } from "./PipelineInspector";

/** The backend's `done` event reports `context_tokens` — an estimate (chars/4)
 * of the query + retrieved context + answer text each exchange actually used,
 * not a flat per-exchange guess. This budget is a conservative slice of a
 * typical small-context-window model, matched to how much retrieved-chunk
 * context this app's retrieval stage (~8 chunks) tends to assemble per
 * exchange before quality degrades. */
const MAX_CONTEXT_TOKENS_PER_SESSION = 4200;
const WARN_AT_PERCENT = 65;

const EXAMPLE_QUERY =
  "Compare attention-efficiency approaches across these papers since 2019.";
const MAX_HISTORY_MESSAGES = 8;

let exchangeCounter = 0;
let sessionCounter = 0;

/**
 * The main chat interface: a scrolling conversation thread (not a single
 * question-and-answer panel), a session history rail, a per-session context
 * meter that disables the input and hands off to a fresh session once the
 * usable range is spent, and a paper-upload picker. Combines the three
 * interaction concepts explored separately (conversation thread, focus-ask
 * input, workspace-with-history) into one interface.
 */
export function ChatWorkspace() {
  const [query, setQuery] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [archivedSessions, setArchivedSessions] = useState<ArchivedSession[]>([]);
  const [uploads, setUploads] = useState<UploadItem[]>([]);
  const [showInspector, setShowInspector] = useState(false);
  const [sessionId] = useState(() => getSessionId());

  const abortRef = useRef<AbortController | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const auth0 = useOptionalAuth0();

  // Load this browser session's existing uploads (if any) on mount — they outlive
  // conversation-thread handovers, so they may already exist from before this page
  // load (specs/002-user-paper-upload).
  useEffect(() => {
    if (!sessionId) return;
    listUploads(sessionId)
      .then(({ items }) => {
        setUploads(
          items.map((item) => ({
            id: String(item.paper_id),
            fileName: item.filename,
            status: item.upload_status,
            detail: item.status_detail ?? "",
          })),
        );
      })
      .catch(() => {
        // Nothing to show yet, or the backend was briefly unreachable — non-fatal;
        // the rail just starts empty.
      });
  }, [sessionId]);

  const lastExchange = exchanges[exchanges.length - 1] ?? null;
  const isStreaming = lastExchange?.status === "streaming";
  const tokensUsed = exchanges.reduce((sum, ex) => sum + (ex.contextTokens ?? 0), 0);
  const limitReached = tokensUsed >= MAX_CONTEXT_TOKENS_PER_SESSION;
  const contextPercent = Math.min(100, (tokensUsed / MAX_CONTEXT_TOKENS_PER_SESSION) * 100);
  const contextWarn = contextPercent >= WARN_AT_PERCENT;
  const totalSources = new Set(exchanges.flatMap((ex) => ex.sources.map((s) => s.paper_id)))
    .size;
  const activeUploadCount = uploads.filter((u) => u.status !== "failed").length;

  /**
   * Fetches a fresh access token when authenticated, undefined otherwise. Never
   * throws — a token-fetch failure just means the request goes out with no
   * Authorization header, which the backend's fail-open gate (Principle VII)
   * already treats identically to "not logged in."
   */
  async function getAccessToken(): Promise<string | undefined> {
    if (!auth0?.isAuthenticated) return undefined;
    try {
      return await auth0.getAccessTokenSilently();
    } catch {
      return undefined;
    }
  }

  function recentConversation(): ConversationMessage[] {
    return exchanges
      .filter((ex) => ex.status === "done" && ex.answer.trim().length > 0)
      .slice(-MAX_HISTORY_MESSAGES / 2)
      .flatMap((ex) => [
        { role: "user" as const, content: ex.query },
        { role: "assistant" as const, content: ex.answer },
      ]);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed || isStreaming || limitReached) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    const id = `ex-${exchangeCounter++}`;
    const streamStart = performance.now();
    let wroteAnswerLine = false;
    let citationLineCount = 0;

    setExchanges((prev) => [...prev, newExchange(trimmed, id)]);
    setQuery("");

    function updateExchange(updater: (ex: Exchange) => Exchange) {
      setExchanges((prev) => prev.map((ex) => (ex.id === id ? updater(ex) : ex)));
    }
    function pushTrace(entry: Omit<TraceEntry, "elapsedMs">) {
      updateExchange((ex) => ({
        ...ex,
        trace: [...ex.trace, { ...entry, elapsedMs: performance.now() - streamStart }],
      }));
    }

    try {
      const accessToken = await getAccessToken();
      const conversation = recentConversation();
      for await (const event of postQueryStream(
        trimmed,
        undefined,
        controller.signal,
        accessToken,
        sessionId,
        conversation,
      )) {
        updateExchange((ex) => ({ ...ex, events: [...ex.events, event] }));

        switch (event.event) {
          case "routing_decision":
            updateExchange((ex) => ({
              ...ex,
              route: event.data.route,
              confidence: event.data.confidence,
            }));
            pushTrace({
              id: "routing",
              icon: "route",
              label: `Routed to ${event.data.route}`,
              detail: `confidence ${event.data.confidence.toFixed(2)}`,
            });
            break;
          case "retrieval_started":
            updateExchange((ex) => ({ ...ex, candidatePapers: event.data.candidate_papers }));
            pushTrace({
              id: "retrieval",
              icon: "search",
              label: "Searching corpus",
              detail: `${event.data.candidate_papers} candidate chunks`,
            });
            break;
          case "sources_retrieved":
            updateExchange((ex) => ({ ...ex, sources: event.data.sources }));
            pushTrace({
              id: "sources",
              icon: "search",
              label: `${event.data.sources.length} source${event.data.sources.length === 1 ? "" : "s"} selected`,
              detail:
                event.data.sources.length > 0
                  ? `top match ${event.data.sources[0].score.toFixed(2)}`
                  : "no strong match",
            });
            break;
          case "token":
            updateExchange((ex) => ({ ...ex, answer: ex.answer + event.data.text }));
            if (!wroteAnswerLine) {
              wroteAnswerLine = true;
              pushTrace({
                id: "write",
                icon: "write",
                label: "Writing answer",
                detail: "streaming tokens",
              });
            }
            break;
          case "citation_verified":
            updateExchange((ex) => ({
              ...ex,
              citations: [
                ...ex.citations,
                {
                  claim: event.data.claim,
                  nodeId: event.data.node_id,
                  status: event.data.status,
                },
              ],
            }));
            citationLineCount += 1;
            pushTrace({
              id: `cite-${citationLineCount}`,
              icon: "verify",
              label: "Citation verified",
              detail: event.data.node_id,
            });
            break;
          case "guardrail_flag":
            updateExchange((ex) => ({
              ...ex,
              guardrailFlags: [
                ...ex.guardrailFlags,
                { claim: event.data.claim, status: event.data.status },
              ],
            }));
            citationLineCount += 1;
            pushTrace({
              id: `cite-${citationLineCount}`,
              icon: "verify",
              label: "Citation flagged",
              detail: event.data.status,
              tone: "warn",
            });
            break;
          case "done":
            updateExchange((ex) => ({
              ...ex,
              status: "done",
              finalConfidence: event.data.final_confidence,
              answerMode: event.data.answer_mode,
              contextTokens: event.data.context_tokens,
            }));
            pushTrace({
              id: "done",
              icon: "check",
              label: "Done",
              detail: `final confidence ${Math.round(event.data.final_confidence * 100)}%`,
            });
            break;
        }
      }
      // Defensive: every real route ends with a `done` event, but never leave
      // an exchange stuck showing a spinner if the stream just ends quietly.
      updateExchange((ex) => (ex.status === "streaming" ? { ...ex, status: "done" } : ex));
    } catch (err) {
      if (controller.signal.aborted) return;
      const message =
        err instanceof ApiError
          ? err.message
          : "Could not reach the ResearchHub API. Is the backend running?";
      updateExchange((ex) => ({ ...ex, status: "error", errorMessage: message }));
    }
  }

  function handleStartNewSession() {
    if (exchanges.length > 0) {
      setArchivedSessions((prev) => [
        {
          id: `sess-${sessionCounter++}`,
          exchanges,
          archivedAt: Date.now(),
          reason: "handover",
        },
        ...prev,
      ]);
    }
    setExchanges([]);
    setQuery("");
  }

  function handleUploadClick() {
    fileInputRef.current?.click();
  }

  /** Polls GET /api/v1/uploads every 1.5s until this paper leaves "processing" (or
   * we give up after 120 tries, ~3min) — the background ingestion job on the backend
   * runs independently of this request, so there's no push notification for it. */
  function pollUploadStatus(paperId: number, attempt = 0) {
    const MAX_ATTEMPTS = 120;
    window.setTimeout(async () => {
      try {
        const { items } = await listUploads(sessionId);
        const match = items.find((item) => item.paper_id === paperId);
        if (!match) return; // removed in the meantime

        if (match.upload_status === "processing" && attempt < MAX_ATTEMPTS) {
          pollUploadStatus(paperId, attempt + 1);
          return;
        }
        setUploads((prev) =>
          prev.map((u) =>
            u.id === String(paperId)
              ? { ...u, status: match.upload_status, detail: match.status_detail ?? "" }
              : u,
          ),
        );
      } catch {
        // Transient network hiccup while polling — leave status as-is, the next
        // scheduled attempt (or the user reopening the app) will pick it back up.
      }
    }, 1500);
  }

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    try {
      const accepted = await uploadPaper(file, sessionId);
      const id = String(accepted.paper_id);
      setUploads((prev) => [
        ...prev,
        { id, fileName: accepted.filename, status: "processing", detail: "" },
      ]);
      pollUploadStatus(accepted.paper_id);
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Could not reach the ResearchHub API. Is the backend running?";
      setUploads((prev) => [
        ...prev,
        { id: `failed-${Date.now()}`, fileName: file.name, status: "failed", detail: message },
      ]);
    }
  }

  async function handleRemoveUpload(id: string) {
    setUploads((prev) => prev.filter((u) => u.id !== id));
    const paperId = Number(id);
    if (!Number.isFinite(paperId)) return; // a client-only "failed to upload" row
    try {
      await deleteUpload(paperId, sessionId);
    } catch {
      // Best-effort — the item is already gone from this view; a row that failed to
      // delete server-side still expires on its own 24h clock regardless.
    }
  }

  const guardrailRows = lastExchange
    ? [
        ...lastExchange.citations.map((c) => ({ label: `${c.nodeId} verified`, ok: true })),
        ...lastExchange.guardrailFlags.map((f) => ({
          label: `${f.claim.slice(0, 36)}${f.claim.length > 36 ? "…" : ""}`,
          ok: false,
        })),
      ]
    : [];

  return (
    <div className="flex h-[640px] max-h-[75vh] w-full flex-col overflow-hidden border-2 border-ink bg-surface sm:flex-row">
      <SessionRail
        exchanges={exchanges}
        archivedSessions={archivedSessions}
        uploads={uploads}
        onRemoveUpload={handleRemoveUpload}
      />

      <div className="flex min-w-0 flex-1 overflow-hidden">
        <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
          <div className="flex flex-none items-center justify-between border-b-2 border-ink px-4 py-2.5">
            <p className="font-[family-name:var(--font-mono)] text-[11px] font-bold uppercase tracking-widest text-ink-soft">
              Ask the corpus
            </p>
            <button
              type="button"
              onClick={() => setShowInspector((v) => !v)}
              aria-pressed={showInspector}
              className={`inline-flex items-center gap-1.5 border-2 px-2.5 py-1 font-[family-name:var(--font-mono)] text-[11px] font-medium uppercase tracking-wide transition-colors ${
                showInspector
                  ? "border-accent bg-accent text-accent-ink"
                  : "border-ink text-ink-soft hover:bg-ink hover:text-surface"
              }`}
            >
              <SlidersHorizontal aria-hidden="true" className="h-3 w-3" />
              Pipeline detail
            </button>
          </div>

          <ChatThread exchanges={exchanges} />

          <div className="flex-none border-t-2 border-ink bg-surface-2 p-3">
            <form
              onSubmit={handleSubmit}
              className="flex items-center gap-2 border-2 border-ink bg-surface py-1 pl-2.5 pr-1 transition-colors focus-within:border-accent"
            >
              <ContextRing
                percent={contextPercent}
                warn={contextWarn}
                tokensUsed={tokensUsed}
                tokenBudget={MAX_CONTEXT_TOKENS_PER_SESSION}
                exchangeCount={exchanges.length}
                sourceCount={totalSources}
                uploadCount={activeUploadCount}
              />

              {!limitReached && (
                <button
                  type="button"
                  onClick={handleUploadClick}
                  title="Upload a PDF"
                  className="flex h-[30px] w-[30px] flex-none items-center justify-center rounded-none text-ink-faint transition-colors hover:bg-accent-soft hover:text-accent"
                >
                  <Plus aria-hidden="true" className="h-4 w-4" />
                </button>
              )}

              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={
                  limitReached
                    ? "Session limit reached — start a new one to keep asking"
                    : EXAMPLE_QUERY
                }
                disabled={isStreaming || limitReached}
                aria-label="Research question"
                className="min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-ink-faint disabled:cursor-not-allowed disabled:italic"
              />

              {limitReached ? (
                <button
                  type="button"
                  onClick={handleStartNewSession}
                  data-testid="start-new-session"
                  className="flex flex-none items-center gap-1.5 whitespace-nowrap border-2 border-accent bg-accent px-4 py-2 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-wide text-accent-ink transition-colors hover:bg-ink hover:border-ink"
                >
                  <RotateCcw aria-hidden="true" className="h-3.5 w-3.5" />
                  Start new session
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={isStreaming || query.trim().length === 0}
                  className="flex h-9 w-9 flex-none items-center justify-center border-2 border-accent bg-accent text-accent-ink transition-colors hover:bg-ink hover:border-ink disabled:cursor-not-allowed disabled:border-border-strong disabled:bg-border-strong"
                >
                  <Send aria-hidden="true" className="h-3.5 w-3.5" />
                </button>
              )}

              <input
                ref={fileInputRef}
                type="file"
                accept="application/pdf"
                onChange={handleFileChange}
                className="hidden"
              />
            </form>
          </div>
        </div>

        {showInspector && (
          <PipelineInspector
            route={lastExchange?.route ?? null}
            confidence={lastExchange?.confidence ?? null}
            candidatePapers={lastExchange?.candidatePapers ?? null}
            sources={lastExchange?.sources ?? []}
            guardrails={guardrailRows}
          />
        )}
      </div>
    </div>
  );
}
