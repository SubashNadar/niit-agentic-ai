"use client";

import { useEffect, useRef, useState } from "react";
import { RotateCcw, Send, SlidersHorizontal } from "lucide-react";
import {
  ApiError,
  deleteUpload,
  getGuards,
  getPapers,
  getSkills,
  listUploads,
  postQueryStream,
  uploadPaper,
} from "@/lib/api";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";
import { getSessionId } from "@/lib/session";
import { setChatCount } from "@/lib/chat-activity";
import {
  newExchange,
  type ArchivedSession,
  type Exchange,
  type UploadItem,
} from "@/lib/chat-session";
import type { TraceEntry } from "./PipelineTraceFeed";
import type { ConversationMessage, Guard, Paper, Skill, SSEEvent } from "@/lib/types";
import { ChatThread } from "./ChatThread";
import { SessionRail } from "./SessionRail";
import { ContextRing } from "./ContextRing";
import { DevToolsDock, type DockTab } from "./DevToolsDock";
import { AttachTray, type ScopeDoc } from "./AttachTray";
import { MentionMenu, mentionKey, type MentionGroup, type MentionItem } from "./MentionMenu";
import { ArchivedSessionModal } from "./ArchivedSessionModal";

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
  const [inspector, setInspector] = useState<{ exchangeId: string; tab: DockTab } | null>(null);
  const [sessionId] = useState(() => getSessionId());
  const [attachedSkillIds, setAttachedSkillIds] = useState<string[]>([]);
  const [attachedGuardIds, setAttachedGuardIds] = useState<string[]>([]);
  const [viewingArchived, setViewingArchived] = useState<ArchivedSession | null>(null);
  const [selectedPaperIds, setSelectedPaperIds] = useState<number[]>([]);
  const [corpusPapers, setCorpusPapers] = useState<Paper[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [guards, setGuards] = useState<Guard[]>([]);
  const [mention, setMention] = useState<{ start: number; query: string } | null>(null);
  const [mentionHighlight, setMentionHighlight] = useState(0);

  const abortRef = useRef<AbortController | null>(null);
  // Smooths bursty backend token delivery into a steady, human-paced reveal.
  // Real delivery is bursty for two independent reasons: the offline stub
  // fallback (llm_client.py's `_stub_tokens`) yields every "token" with zero
  // artificial delay, and a reasoning-style Azure deployment withholds all
  // visible content while it spends its budget on hidden reasoning tokens,
  // then flushes the whole answer in one go. Either way the raw SSE arrival
  // times look identical to the user: an empty bubble that suddenly pops
  // full. `pendingAnswerRef`/`pendingDoneRef` queue what's arrived but not
  // yet shown; `scheduleReveal` drains it at a constant chars/sec.
  const pendingAnswerRef = useRef<Map<string, string>>(new Map());
  const pendingDoneRef = useRef<Map<string, Extract<SSEEvent, { event: "done" }>["data"]>>(
    new Map(),
  );
  const revealFrameRef = useRef<Map<string, number>>(new Map());
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryInputRef = useRef<HTMLInputElement>(null);
  const auth0 = useOptionalAuth0();
  const isAuthenticated = Boolean(auth0?.isAuthenticated);

  // FR-003 / research.md #4: the sidebar's live "Chats" count and the Overview page
  // read this same device-local figure — one archived session, plus the current
  // in-progress one if it has at least one exchange.
  useEffect(() => {
    setChatCount(archivedSessions.length + (exchanges.length > 0 ? 1 : 0));
  }, [archivedSessions.length, exchanges.length]);

  // Shared source lists for both the AttachTray (deliberate browse) and the
  // inline "@" mention autocomplete (fast path) — fetched once here instead of
  // separately per picker so the two stay in sync and never race each other's
  // loading state.
  useEffect(() => {
    let cancelled = false;
    getPapers({ page_size: 100 })
      .then((res) => {
        if (!cancelled) setCorpusPapers(res.items);
      })
      .catch(() => {
        if (!cancelled) setCorpusPapers([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      if (!auth0?.isAuthenticated) {
        return { skills: [], guards: [] };
      }
      try {
        const token = await auth0.getAccessTokenSilently();
        const [skillsRes, guardsRes] = await Promise.all([getSkills(token), getGuards(token)]);
        return {
          skills: skillsRes.items.filter((s) => s.enabled),
          guards: guardsRes.items.filter((g) => g.enabled),
        };
      } catch {
        return { skills: [], guards: [] };
      }
    }

    load().then((result) => {
      if (!cancelled) {
        setSkills(result.skills);
        setGuards(result.guards);
      }
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  // Cancel any in-flight reveal animation on unmount so it never calls
  // setState after the component is gone.
  useEffect(() => {
    return () => {
      revealFrameRef.current.forEach((raf) => cancelAnimationFrame(raf));
    };
  }, []);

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
  // The dock inspects whichever exchange was last clicked via "Sources"/"Why this
  // answer?" (any message, per FR-006), defaulting to the latest one the first time
  // the dock is opened via the top-level "Dev tools" toggle.
  const inspectedExchange = inspector
    ? (exchanges.find((ex) => ex.id === inspector.exchangeId) ?? lastExchange)
    : null;
  const tokensUsed = exchanges.reduce((sum, ex) => sum + (ex.contextTokens ?? 0), 0);
  const limitReached = tokensUsed >= MAX_CONTEXT_TOKENS_PER_SESSION;
  const contextPercent = Math.min(100, (tokensUsed / MAX_CONTEXT_TOKENS_PER_SESSION) * 100);
  const contextWarn = contextPercent >= WARN_AT_PERCENT;
  const totalSources = new Set(exchanges.flatMap((ex) => ex.sources.map((s) => s.paper_id)))
    .size;
  const activeUploadCount = uploads.filter((u) => u.status !== "failed").length;

  const readyUploads = uploads.filter((u) => u.status === "ready");
  const knowledgeDocs: ScopeDoc[] = [
    ...corpusPapers.map((p) => ({ paper_id: p.paper_id, title: p.title, source: "corpus" as const })),
    ...readyUploads.map((u) => ({
      paper_id: Number(u.id),
      title: u.fileName,
      source: "upload" as const,
    })),
  ];

  const mentionGroups: MentionGroup[] = mention
    ? [
        {
          label: "Actions",
          items:
            mention.query.length === 0
              ? [{ kind: "upload", id: "upload", label: "Add files" }]
              : [],
        },
        {
          label: "Documents",
          items: knowledgeDocs
            .filter((d) => d.title.toLowerCase().includes(mention.query.toLowerCase()))
            .map((d) => ({ kind: "paper" as const, id: String(d.paper_id), label: d.title })),
        },
        {
          label: "Skills",
          items: isAuthenticated
            ? skills
                .filter((s) => s.name.toLowerCase().includes(mention.query.toLowerCase()))
                .map((s) => ({ kind: "skill" as const, id: s.skill_id, label: s.name }))
            : [],
        },
        {
          label: "Guards",
          items: isAuthenticated
            ? guards
                .filter((g) => g.name.toLowerCase().includes(mention.query.toLowerCase()))
                .map((g) => ({ kind: "guard" as const, id: g.guard_id, label: g.name }))
            : [],
        },
      ]
    : [];
  const mentionFlatItems: MentionItem[] = mentionGroups.flatMap((g) => g.items);

  function closeMention() {
    setMention(null);
    setMentionHighlight(0);
  }

  function handleQueryChange(e: React.ChangeEvent<HTMLInputElement>) {
    const value = e.target.value;
    setQuery(value);
    const caret = e.target.selectionStart ?? value.length;
    const uptoCaret = value.slice(0, caret);
    const match = uptoCaret.match(/(?:^|\s)@([\w-]*)$/);
    if (match) {
      setMention({ start: caret - match[1].length - 1, query: match[1] });
      setMentionHighlight(0);
    } else if (mention) {
      closeMention();
    }
  }

  function selectMentionItem(item: MentionItem) {
    if (!mention) return;
    if (item.kind === "upload") {
      removeMentionText();
      handleUploadClick();
      return;
    }
    if (item.kind === "paper") {
      const paperId = Number(item.id);
      setSelectedPaperIds((prev) => (prev.includes(paperId) ? prev : [...prev, paperId]));
    } else if (item.kind === "skill") {
      setAttachedSkillIds((prev) => (prev.includes(item.id) ? prev : [...prev, item.id]));
    } else if (item.kind === "guard") {
      setAttachedGuardIds((prev) => (prev.includes(item.id) ? prev : [...prev, item.id]));
    }
    removeMentionText();
  }

  function removeMentionText() {
    setMention((current) => {
      if (!current) return current;
      setQuery((prev) => {
        const end = current.start + 1 + current.query.length;
        return prev.slice(0, current.start) + prev.slice(end);
      });
      return null;
    });
    setMentionHighlight(0);
    queryInputRef.current?.focus();
  }

  function handleQueryKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (!mention) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setMentionHighlight((i) => Math.min(i + 1, Math.max(mentionFlatItems.length - 1, 0)));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setMentionHighlight((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      if (mentionFlatItems.length > 0) {
        e.preventDefault();
        selectMentionItem(mentionFlatItems[Math.min(mentionHighlight, mentionFlatItems.length - 1)]);
      }
    } else if (e.key === "Escape") {
      closeMention();
    }
  }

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

  function updateExchangeById(id: string, updater: (ex: Exchange) => Exchange) {
    setExchanges((prev) => prev.map((ex) => (ex.id === id ? updater(ex) : ex)));
  }

  /** Cancels a running reveal loop for `id`. When `flush` is true, any text that
   * arrived but hadn't been revealed yet (and a queued `done` payload, if any)
   * is applied immediately instead of discarded — used on abort/error/archive so
   * received text is never silently lost, only the animation is skipped. */
  function stopReveal(id: string, flush: boolean) {
    const raf = revealFrameRef.current.get(id);
    if (raf !== undefined) cancelAnimationFrame(raf);
    revealFrameRef.current.delete(id);
    const leftover = pendingAnswerRef.current.get(id);
    const doneData = pendingDoneRef.current.get(id);
    pendingAnswerRef.current.delete(id);
    pendingDoneRef.current.delete(id);
    if (flush && (leftover || doneData)) {
      updateExchangeById(id, (ex) => ({
        ...ex,
        answer: ex.answer + (leftover ?? ""),
        ...(doneData
          ? {
              status: "done" as const,
              finalConfidence: doneData.final_confidence,
              answerMode: doneData.answer_mode,
              contextTokens: doneData.context_tokens,
              guardrails: doneData.guardrails,
            }
          : {}),
      }));
    }
  }

  /** Reveals buffered token text at a steady pace (chars/sec) using real elapsed
   * time, instead of dumping it the instant it arrives — so a burst that lands
   * all at once still reads like a smooth, one-by-one stream. Keeps running
   * until the buffer is empty AND a `done` event has arrived, then applies the
   * deferred done-state update (confidence/answer mode/guardrails) so those
   * never appear before the text they describe has finished animating in. */
  function scheduleReveal(id: string) {
    if (revealFrameRef.current.has(id)) return;
    const REVEAL_CHARS_PER_SEC = 320;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = now - last;
      last = now;
      const pending = pendingAnswerRef.current.get(id) ?? "";
      if (pending.length > 0) {
        const take = Math.max(1, Math.round((REVEAL_CHARS_PER_SEC * dt) / 1000));
        const chunk = pending.slice(0, take);
        const rest = pending.slice(take);
        if (rest) pendingAnswerRef.current.set(id, rest);
        else pendingAnswerRef.current.delete(id);
        updateExchangeById(id, (ex) => ({ ...ex, answer: ex.answer + chunk }));
      }
      const stillPending = pendingAnswerRef.current.has(id);
      const doneData = pendingDoneRef.current.get(id);
      if (!stillPending && doneData) {
        pendingDoneRef.current.delete(id);
        updateExchangeById(id, (ex) => ({
          ...ex,
          status: "done",
          finalConfidence: doneData.final_confidence,
          answerMode: doneData.answer_mode,
          contextTokens: doneData.context_tokens,
          guardrails: doneData.guardrails,
        }));
        revealFrameRef.current.delete(id);
        return;
      }
      if (!stillPending) {
        // Nothing left to show and no `done` yet — pause; the next "token" or
        // "done" event calls scheduleReveal again.
        revealFrameRef.current.delete(id);
        return;
      }
      revealFrameRef.current.set(id, requestAnimationFrame(tick));
    };
    revealFrameRef.current.set(id, requestAnimationFrame(tick));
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
    let receivedDone = false;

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
        attachedSkillIds,
        attachedGuardIds,
        selectedPaperIds,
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
            pendingAnswerRef.current.set(
              id,
              (pendingAnswerRef.current.get(id) ?? "") + event.data.text,
            );
            scheduleReveal(id);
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
            receivedDone = true;
            // Deferred to scheduleReveal's finalize step so status/confidence/
            // guardrails never land before the answer text they describe has
            // finished animating in — see the reveal-buffer comment above.
            pendingDoneRef.current.set(id, event.data);
            scheduleReveal(id);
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
      // Skip this when a real `done` arrived — that case is handled by
      // scheduleReveal once the buffered text finishes revealing.
      if (!receivedDone) {
        updateExchange((ex) => (ex.status === "streaming" ? { ...ex, status: "done" } : ex));
      }
    } catch (err) {
      // Never drop text that actually arrived — flush whatever was buffered
      // but not yet animated in before surfacing the error (or discarding on abort).
      stopReveal(id, true);
      if (controller.signal.aborted) return;
      const message =
        err instanceof ApiError
          ? err.message
          : "Could not reach the ResearchHub API. Is the backend running?";
      updateExchange((ex) => ({ ...ex, status: "error", errorMessage: message }));
    }
  }

  function handleStartNewSession() {
    // Compute the flush locally rather than via stopReveal's setState path —
    // the archived snapshot below reads `exchanges` synchronously, before a
    // queued state update from stopReveal(..., true) would land.
    const flushed = exchanges.map((ex) => {
      const leftover = pendingAnswerRef.current.get(ex.id);
      const doneData = pendingDoneRef.current.get(ex.id);
      stopReveal(ex.id, false);
      if (!leftover && !doneData) return ex;
      return {
        ...ex,
        answer: ex.answer + (leftover ?? ""),
        ...(doneData
          ? {
              status: "done" as const,
              finalConfidence: doneData.final_confidence,
              answerMode: doneData.answer_mode,
              contextTokens: doneData.context_tokens,
              guardrails: doneData.guardrails,
            }
          : {}),
      };
    });
    if (flushed.length > 0) {
      setArchivedSessions((prev) => [
        {
          id: `sess-${sessionCounter++}`,
          exchanges: flushed,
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

  return (
    <div className="flex h-[640px] max-h-[75vh] w-full flex-col overflow-hidden rounded-xl border border-border bg-surface sm:flex-row">
      <SessionRail
        exchanges={exchanges}
        archivedSessions={archivedSessions}
        uploads={uploads}
        onRemoveUpload={handleRemoveUpload}
        onViewArchived={setViewingArchived}
        onDeleteArchived={(sessionId) =>
          setArchivedSessions((prev) => prev.filter((s) => s.id !== sessionId))
        }
      />

      {viewingArchived && (
        <ArchivedSessionModal session={viewingArchived} onClose={() => setViewingArchived(null)} />
      )}

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
          <div className="flex flex-none items-center justify-between border-b border-border px-4 py-2.5">
            <p className="font-[family-name:var(--font-mono)] text-[11px] font-bold uppercase tracking-widest text-ink-soft">
              Ask the corpus
            </p>
            <button
              type="button"
              onClick={() =>
                setInspector((v) =>
                  v ? null : lastExchange ? { exchangeId: lastExchange.id, tab: "sources" } : null,
                )
              }
              aria-pressed={inspector !== null}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 font-[family-name:var(--font-mono)] text-[11px] font-medium uppercase tracking-wide transition-colors ${
                inspector !== null
                  ? "border-accent bg-accent-soft text-accent"
                  : "border-border-strong text-ink-soft hover:bg-surface-2 hover:text-ink"
              }`}
            >
              <SlidersHorizontal aria-hidden="true" className="h-3 w-3" />
              Dev tools
            </button>
          </div>

          <ChatThread
            exchanges={exchanges}
            inspectedExchangeId={inspector?.exchangeId ?? null}
            onInspect={(exchangeId, tab) => setInspector({ exchangeId, tab })}
          />

          <div className="flex-none border-t border-border bg-surface-2 p-3">
            <form
              onSubmit={handleSubmit}
              className="relative flex items-center gap-2 rounded-lg border border-border-strong bg-surface py-1 pl-2.5 pr-1 transition-colors focus-within:border-accent"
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
                <AttachTray
                  knowledgeDocs={knowledgeDocs}
                  skills={skills}
                  guards={guards}
                  isAuthenticated={isAuthenticated}
                  selectedPaperIds={selectedPaperIds}
                  onTogglePaper={(paperId) =>
                    setSelectedPaperIds((prev) =>
                      prev.includes(paperId)
                        ? prev.filter((id) => id !== paperId)
                        : [...prev, paperId],
                    )
                  }
                  attachedSkillIds={attachedSkillIds}
                  attachedGuardIds={attachedGuardIds}
                  onToggleSkill={(id) =>
                    setAttachedSkillIds((prev) =>
                      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id],
                    )
                  }
                  onToggleGuard={(id) =>
                    setAttachedGuardIds((prev) =>
                      prev.includes(id) ? prev.filter((g) => g !== id) : [...prev, id],
                    )
                  }
                  onUploadClick={handleUploadClick}
                />
              )}

              {mention && (
                <MentionMenu
                  groups={mentionGroups}
                  highlightedKey={
                    mentionFlatItems[mentionHighlight]
                      ? mentionKey(mentionFlatItems[mentionHighlight])
                      : null
                  }
                  onSelect={selectMentionItem}
                />
              )}

              <input
                ref={queryInputRef}
                type="text"
                value={query}
                onChange={handleQueryChange}
                onKeyDown={handleQueryKeyDown}
                onBlur={closeMention}
                placeholder={
                  limitReached
                    ? "Session limit reached — start a new one to keep asking"
                    : `${EXAMPLE_QUERY} (type @ to attach)`
                }
                disabled={isStreaming || limitReached}
                aria-label="Research question"
                aria-autocomplete="list"
                className="min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-ink-faint disabled:cursor-not-allowed"
              />

              {limitReached ? (
                <button
                  type="button"
                  onClick={handleStartNewSession}
                  data-testid="start-new-session"
                  className="flex flex-none items-center gap-1.5 whitespace-nowrap rounded-lg bg-accent px-4 py-2 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-wide text-accent-ink transition hover:opacity-90"
                >
                  <RotateCcw aria-hidden="true" className="h-3.5 w-3.5" />
                  Start new session
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={isStreaming || query.trim().length === 0}
                  className="flex h-9 w-9 flex-none items-center justify-center rounded-lg bg-accent text-accent-ink transition hover:opacity-90 disabled:cursor-not-allowed disabled:bg-surface-2 disabled:text-ink-faint"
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

          {inspector !== null && (
            <DevToolsDock
              route={inspectedExchange?.route ?? null}
              confidence={inspectedExchange?.confidence ?? null}
              candidatePapers={inspectedExchange?.candidatePapers ?? null}
              sources={inspectedExchange?.sources ?? []}
              guardrails={inspectedExchange?.guardrails ?? []}
              tokensUsed={tokensUsed}
              tokenBudget={MAX_CONTEXT_TOKENS_PER_SESSION}
              exchangeCount={exchanges.length}
              sourceCount={totalSources}
              uploadCount={activeUploadCount}
              activeTab={inspector.tab}
              onTabChange={(tab) =>
                setInspector((v) => (v ? { ...v, tab } : v))
              }
            />
          )}
      </div>
    </div>
  );
}
