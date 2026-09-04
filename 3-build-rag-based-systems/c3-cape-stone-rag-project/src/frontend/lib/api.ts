import { parseSSE } from "./sse";
import type {
  Escalation,
  EscalationStatus,
  PaperDetail,
  PaperFilters,
  PaperListResponse,
  QueryResponse,
  ResolveEscalationInput,
  SSEEvent,
  UploadAccepted,
  ConversationMessage,
  UploadListResponse,
} from "./types";

/**
 * Base URL of the FastAPI backend. Read from the environment at build/runtime
 * so it can be pointed at Render in production while defaulting to the local
 * dev server. See .env.example.
 */
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function assertOk(res: Response): Promise<void> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      // response wasn't JSON — fall back to statusText
    }
    throw new ApiError(detail, res.status);
  }
}

function buildQuery(filters: PaperFilters): string {
  const params = new URLSearchParams();
  if (filters.year !== undefined) params.set("year", String(filters.year));
  if (filters.venue) params.set("venue", filters.venue);
  if (filters.author) params.set("author", filters.author);
  if (filters.keyword) params.set("keyword", filters.keyword);
  params.set("page", String(filters.page ?? 1));
  params.set("page_size", String(filters.page_size ?? 20));
  return params.toString();
}

/** GET /api/v1/papers?year=&venue=&author=&keyword=&page=&page_size= */
export async function getPapers(
  filters: PaperFilters = {},
): Promise<PaperListResponse> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/papers?${buildQuery(filters)}`,
  );
  await assertOk(res);
  return res.json() as Promise<PaperListResponse>;
}

/** GET /api/v1/papers/{paper_id} */
export async function getPaper(paperId: number): Promise<PaperDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/papers/${paperId}`);
  await assertOk(res);
  return res.json() as Promise<PaperDetail>;
}

/**
 * specs/003-auth0-access-tier: only attach Authorization when a token is present.
 * Callers (QueryChat) fetch a fresh token via Auth0's getAccessTokenSilently()
 * before calling — when the user isn't authenticated, no header is sent at all,
 * and the backend's fail-open gate treats that identically to an invalid one
 * (contracts/auth-gating.md), so there's no special "logged out" request shape.
 */
function authHeaders(accessToken?: string): Record<string, string> {
  return accessToken ? { Authorization: `Bearer ${accessToken}` } : {};
}

/**
 * specs/002-user-paper-upload: only attach X-Session-Id when one is given. Absent, the
 * backend treats a request exactly as it already does for every client that predates
 * this feature — shared-corpus-only, no uploads considered.
 */
function sessionHeaders(sessionId?: string): Record<string, string> {
  return sessionId ? { "X-Session-Id": sessionId } : {};
}

/**
 * POST /api/v1/query — non-streaming fallback. The main chat UI uses
 * postQueryStream instead; this exists for callers that want a single
 * final response with no intermediate SSE events.
 */
export async function postQuery(
  query: string,
  conversationId?: string,
  accessToken?: string,
  sessionId?: string,
  conversation: ConversationMessage[] = [],
): Promise<QueryResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(accessToken),
      ...sessionHeaders(sessionId),
    },
    body: JSON.stringify({ query, conversation_id: conversationId, conversation }),
  });
  await assertOk(res);
  return res.json() as Promise<QueryResponse>;
}

/**
 * POST /api/v1/query/stream — the main chat path. Calls the backend
 * directly via fetch + ReadableStream (not a Next.js API-route proxy, not
 * native EventSource, which cannot carry a POST body) and yields typed
 * SSEEvent objects as they arrive. See STRATEGY.md §6.
 */
export async function* postQueryStream(
  query: string,
  conversationId?: string,
  signal?: AbortSignal,
  accessToken?: string,
  sessionId?: string,
  conversation: ConversationMessage[] = [],
): AsyncGenerator<SSEEvent, void, unknown> {
  const res = await fetch(`${API_BASE_URL}/api/v1/query/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(accessToken),
      ...sessionHeaders(sessionId),
    },
    body: JSON.stringify({ query, conversation_id: conversationId, conversation }),
    signal,
  });
  await assertOk(res);
  if (!res.body) {
    throw new ApiError("Response had no readable body", res.status);
  }
  yield* parseSSE(res.body);
}

/** POST /api/v1/uploads (multipart) — specs/002-user-paper-upload. */
export async function uploadPaper(
  file: File,
  sessionId: string,
): Promise<UploadAccepted> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE_URL}/api/v1/uploads`, {
    method: "POST",
    headers: sessionHeaders(sessionId),
    body: formData,
  });
  await assertOk(res);
  return res.json() as Promise<UploadAccepted>;
}

/** GET /api/v1/uploads */
export async function listUploads(sessionId: string): Promise<UploadListResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/uploads`, {
    headers: sessionHeaders(sessionId),
  });
  await assertOk(res);
  return res.json() as Promise<UploadListResponse>;
}

/** DELETE /api/v1/uploads/{paper_id} */
export async function deleteUpload(paperId: number, sessionId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/uploads/${paperId}`, {
    method: "DELETE",
    headers: sessionHeaders(sessionId),
  });
  await assertOk(res);
}

/** GET /api/v1/escalations?status= — the human-handoff reviewer queue. */
export async function getEscalations(
  status: EscalationStatus = "pending",
): Promise<Escalation[]> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/escalations?status=${status}`,
  );
  await assertOk(res);
  return res.json() as Promise<Escalation[]>;
}

/** GET /api/v1/escalations/{id} */
export async function getEscalation(escalationId: string): Promise<Escalation> {
  const res = await fetch(`${API_BASE_URL}/api/v1/escalations/${escalationId}`);
  await assertOk(res);
  return res.json() as Promise<Escalation>;
}

/** POST /api/v1/escalations/{id}/claim */
export async function claimEscalation(escalationId: string): Promise<Escalation> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/escalations/${escalationId}/claim`,
    { method: "POST" },
  );
  await assertOk(res);
  return res.json() as Promise<Escalation>;
}

/** POST /api/v1/escalations/{id}/resolve */
export async function resolveEscalation(
  escalationId: string,
  payload: ResolveEscalationInput = {},
): Promise<Escalation> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/escalations/${escalationId}/resolve`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  await assertOk(res);
  return res.json() as Promise<Escalation>;
}
