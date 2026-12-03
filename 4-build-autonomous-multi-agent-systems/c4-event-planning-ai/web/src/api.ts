import type {
  BriefInput,
  ConversationSummary,
  ConversationView,
  Me,
  PackInfo,
  PlanPayload,
  PlanSummary,
  Token,
} from "./types";
import { parseSSE, type ChatEvent } from "./lib/sse";

const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  token?: string | null;
}

async function errorDetail(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map((item: { msg?: string }) => item.msg ?? "Invalid input").join("; ");
    }
  } catch {
    // Body was not JSON; fall through to the status text.
  }
  return response.statusText || `Request failed (${response.status})`;
}

export async function request<T>(path: string, { method = "GET", body, token }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    throw new ApiError(response.status, await errorDetail(response));
  }
  return (await response.json()) as T;
}

/**
 * Sends one customer message and calls `onEvent` for each streamed frame.
 * Resolves when the server closes the stream after the `done` frame.
 */
export async function streamMessage(
  token: string,
  conversationId: string,
  content: string,
  onEvent: (event: ChatEvent) => void,
): Promise<void> {
  const response = await fetch(`${BASE_URL}/chat/conversations/${conversationId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ content }),
  });
  if (!response.ok || !response.body) {
    throw new ApiError(response.status, await errorDetail(response));
  }
  for await (const event of parseSSE(response.body)) {
    onEvent(event);
  }
}

export const api = {
  startConversation: (token: string) =>
    request<ConversationView>("/chat/conversations", { method: "POST", token }),
  listConversations: (token: string) => request<ConversationSummary[]>("/chat/conversations", { token }),
  getConversation: (token: string, conversationId: string) =>
    request<ConversationView>(`/chat/conversations/${conversationId}`, { token }),
  signup: (email: string, password: string) =>
    request<Token>("/auth/signup", { method: "POST", body: { email, password } }),
  login: (email: string, password: string) =>
    request<Token>("/auth/login", { method: "POST", body: { email, password } }),
  me: (token: string) => request<Me>("/me", { token }),
  listPlans: (token: string) => request<PlanSummary[]>("/plans", { token }),
  getPlan: (token: string, planId: string) => request<PlanPayload>(`/plans/${planId}`, { token }),
  createPlan: (token: string, brief: BriefInput) =>
    request<PlanPayload>("/plans", { method: "POST", body: brief, token }),
  adjustPlan: (token: string, planId: string, changes: Partial<BriefInput>) =>
    request<PlanPayload>(`/plans/${planId}/adjust`, { method: "POST", body: changes, token }),
  packs: () => request<PackInfo[]>("/billing/packs"),
  checkout: (token: string, pack: string) =>
    request<{ url: string }>("/billing/checkout", { method: "POST", body: { pack }, token }),
};
