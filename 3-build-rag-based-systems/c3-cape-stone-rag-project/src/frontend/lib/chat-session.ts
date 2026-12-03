import type { AnswerMode, CitationStatus, GuardrailResult, Route, SSEEvent, Source } from "./types";
import type { TraceEntry } from "@/components/PipelineTraceFeed";

export interface VerifiedCitation {
  claim: string;
  nodeId: string;
  status: CitationStatus;
}

export interface GuardrailFlag {
  claim: string;
  status: string;
}

export type ExchangeStatus = "streaming" | "done" | "error";

/** One question-and-answer pair in the conversation thread, with everything
 * the pipeline reported while answering it. */
export interface Exchange {
  id: string;
  query: string;
  status: ExchangeStatus;
  errorMessage: string | null;
  events: SSEEvent[];
  route: Route | null;
  confidence: number | null;
  candidatePapers: number | null;
  sources: Source[];
  answer: string;
  citations: VerifiedCitation[];
  guardrailFlags: GuardrailFlag[];
  /** specs/004-graphite-workspace-redesign: the real built-in + user-Guard
   * evaluation results from the `done` event's `guardrails` field — shown in
   * the chat dock's Guards tab. Empty until the exchange completes. */
  guardrails: GuardrailResult[];
  finalConfidence: number | null;
  answerMode: AnswerMode | null;
  trace: TraceEntry[];
  /** Estimated tokens (query + retrieved context + answer) this exchange
   * consumed, from the backend's `done` event — real measured text size, not
   * a flat per-exchange guess. Null until the exchange completes. */
  contextTokens: number | null;
}

export function newExchange(query: string, id: string): Exchange {
  return {
    id,
    query,
    status: "streaming",
    errorMessage: null,
    events: [],
    route: null,
    confidence: null,
    candidatePapers: null,
    sources: [],
    answer: "",
    citations: [],
    guardrailFlags: [],
    guardrails: [],
    finalConfidence: null,
    answerMode: null,
    trace: [],
    contextTokens: null,
  };
}

/** A prior conversation, archived when a handover happens. */
export interface ArchivedSession {
  id: string;
  exchanges: Exchange[];
  archivedAt: number;
  reason: "handover" | "manual";
}

export type UploadStatus = "processing" | "ready" | "failed";

/** A file the user picked to upload, mirroring the real ingestion backend's
 * (specs/002-user-paper-upload) reported status for it. */
export interface UploadItem {
  id: string;
  fileName: string;
  status: UploadStatus;
  detail: string;
}
