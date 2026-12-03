// TypeScript mirror of the backend SSE event union and REST response shapes.
// MUST match src/backend/app/services/streaming/events.py exactly — see
// docs/architecture/STRATEGY.md §6 for the authoritative contract.

export type Route = "RAG" | "SQL" | "HYBRID" | "CLARIFY";
export type CitationStatus = "confirmed" | "unverified";
/** Which generation path produced the answer — added by specs/003-auth0-access-tier. */
export type AnswerMode = "full_ai" | "fallback";

export interface Source {
  paper_id: number;
  title: string;
  score: number;
}

export interface Citation {
  claim: string;
  node_id: string;
  paper_id: number;
  status: CitationStatus;
}

/** specs/004-graphite-workspace-redesign: one built-in or user-created Guard's
 * pass/fail outcome for a single answer. */
export interface GuardrailResult {
  name: string;
  passed: boolean;
  detail: string;
  /** "refuse" | "warn" for a user-created Guard's result, null for a built-in guardrail. */
  behavior: "refuse" | "warn" | null;
}

export interface ConversationMessage {
  role: "user" | "assistant";
  content: string;
}

/** Discriminated union of every SSE event the query stream can emit, in order. */
export type SSEEvent =
  | { event: "routing_decision"; data: { route: Route; confidence: number } }
  | { event: "retrieval_started"; data: { candidate_papers: number } }
  | { event: "sources_retrieved"; data: { sources: Source[] } }
  | { event: "token"; data: { text: string } }
  | {
      event: "citation_verified";
      data: { claim: string; node_id: string; status: CitationStatus };
    }
  | { event: "guardrail_flag"; data: { claim: string; status: string } }
  | {
      event: "done";
      data: {
        final_confidence: number;
        answer_mode: AnswerMode;
        context_tokens: number;
        guardrails: GuardrailResult[];
      };
    };

export type SSEEventName = SSEEvent["event"];

/** Response shape of the non-streaming POST /api/v1/query fallback endpoint. */
export interface QueryResponse {
  answer: string;
  citations: Citation[];
  confidence: number;
  route_used: Route;
  sources: Source[];
  answer_mode: AnswerMode;
  guardrails: GuardrailResult[];
}

export interface Author {
  name: string;
  affiliation: string | null;
}

/** Response shape of GET /api/v1/papers and GET /api/v1/papers/{paper_id}. */
export interface Paper {
  paper_id: number;
  title: string;
  abstract: string;
  publication_year: number;
  publication_venue: string;
  doi: string | null;
  arxiv_id: string | null;
  citation_count: number;
  authors: Author[];
  keywords: string[];
}

/**
 * Live enrichment from app/services/integrations/mcp_client.py (Semantic Scholar).
 * Only present when the backend's MCP_SERVER_URL is configured and the lookup
 * succeeded; absent (not null-filled) otherwise.
 */
export interface ExternalMetadata {
  source: string;
  semantic_scholar_id: string | null;
  citation_count: number | null;
  reference_count: number | null;
  url: string | null;
}

/** One entry in a citation-graph list — matches the backend's RelatedPaperOut. */
export interface RelatedPaper {
  paper_id: number;
  title: string;
}

/** GET /api/v1/papers/{paper_id} extends Paper with citation graph entries. */
export interface PaperDetail extends Paper {
  citing_papers: RelatedPaper[];
  cited_papers: RelatedPaper[];
  external_metadata: ExternalMetadata | null;
}

export interface PaperListResponse {
  items: Paper[];
  total: number;
  page: number;
  page_size: number;
}

export interface PaperFilters {
  year?: number;
  venue?: string;
  author?: string;
  keyword?: string;
  page?: number;
  page_size?: number;
}

/** specs/002-user-paper-upload — mirrors src/backend/app/schemas/upload.py exactly. */
export type BackendUploadStatus = "processing" | "ready" | "failed";

export interface UploadAccepted {
  paper_id: number;
  filename: string;
  upload_status: BackendUploadStatus;
}

export interface UploadListItemDTO {
  paper_id: number;
  filename: string;
  upload_status: BackendUploadStatus;
  status_detail: string | null;
  uploaded_at: string;
  expires_at: string | null;
}

export interface UploadListResponse {
  items: UploadListItemDTO[];
}

/** Mirrors src/backend/app/routers/escalations.py's EscalationOut exactly —
 * the human-handoff reviewer queue, STRATEGY.md §7. */
export type EscalationStatus = "pending" | "in_review" | "resolved";

export interface Escalation {
  escalation_id: string;
  status: EscalationStatus;
  conversation: ConversationMessage[];
  final_answer_attempt: string | null;
  retrieved_sources: Source[];
  failed_guardrails: string[];
  routing_trace: { route?: Route; confidence?: number };
  suggested_reviewer_expertise: string[];
  resolution_answer: string | null;
  resolution_notes: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface ResolveEscalationInput {
  resolution_answer?: string;
  resolution_notes?: string;
}

/** Mirrors src/backend/app/schemas/skill.py — specs/004-graphite-workspace-redesign. */
export interface Skill {
  skill_id: string;
  name: string;
  instructions: string;
  enabled: boolean;
  usage_count: number;
  created_at: string;
  updated_at: string | null;
}

export interface SkillListResponse {
  items: Skill[];
}

export interface SkillInput {
  name: string;
  instructions: string;
  enabled?: boolean;
}

/** Mirrors src/backend/app/schemas/guard.py. */
export type GuardBehavior = "refuse" | "warn";

export interface Guard {
  guard_id: string;
  name: string;
  rule: string;
  behavior: GuardBehavior;
  enabled: boolean;
  usage_count: number;
  created_at: string;
  updated_at: string | null;
}

export interface GuardListResponse {
  items: Guard[];
}

export interface GuardInput {
  name: string;
  rule: string;
  behavior?: GuardBehavior;
  enabled?: boolean;
}

/** Mirrors src/backend/app/schemas/usage.py. */
export interface UsageSnapshot {
  documents_indexed: number;
  documents_by_status: Record<string, number>;
  queries_last_24h: number;
  queries_last_7d: number;
  queries_by_route: Record<string, number>;
  avg_confidence_last_7d: number | null;
  open_escalations: number;
  resolved_escalations: number;
}
