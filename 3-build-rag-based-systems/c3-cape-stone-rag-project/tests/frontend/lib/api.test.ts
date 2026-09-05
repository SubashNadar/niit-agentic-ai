import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { ApiError, getPaper, getPapers, postQuery } from "@/lib/api";
import type { PaperDetail, PaperListResponse, QueryResponse } from "@/lib/types";

const API_BASE_URL = "http://localhost:8000";

const paperListResponse: PaperListResponse = {
  items: [
    {
      paper_id: 1,
      title: "Attention Is All You Need",
      abstract: "The Transformer architecture...",
      publication_year: 2017,
      publication_venue: "NeurIPS",
      doi: "10.5555/attn",
      arxiv_id: "1706.03762",
      citation_count: 100000,
      authors: [{ name: "Ashish Vaswani", affiliation: "Google Brain" }],
      keywords: ["transformers", "attention"],
    },
  ],
  total: 1,
  page: 1,
  page_size: 20,
};

const paperDetailResponse: PaperDetail = {
  ...paperListResponse.items[0],
  citing_papers: [{ paper_id: 2, title: "BERT" }],
  cited_papers: [],
  external_metadata: null,
};

const queryResponse: QueryResponse = {
  answer: "Transformers replace recurrence with self-attention.",
  citations: [
    {
      claim: "Transformers replace recurrence with self-attention.",
      node_id: "chunk-1",
      paper_id: 1,
      status: "confirmed",
    },
  ],
  confidence: 0.9,
  route_used: "RAG",
  sources: [{ paper_id: 1, title: "Attention Is All You Need", score: 0.95 }],
  answer_mode: "full_ai",
};

const server = setupServer(
  http.get(`${API_BASE_URL}/api/v1/papers`, ({ request }) => {
    const url = new URL(request.url);
    if (url.searchParams.get("venue") === "nowhere") {
      return HttpResponse.json(
        { ...paperListResponse, items: [], total: 0 },
        { status: 200 },
      );
    }
    return HttpResponse.json(paperListResponse);
  }),
  http.get(`${API_BASE_URL}/api/v1/papers/1`, () =>
    HttpResponse.json(paperDetailResponse),
  ),
  http.get(`${API_BASE_URL}/api/v1/papers/404`, () =>
    HttpResponse.json({ detail: "Paper not found" }, { status: 404 }),
  ),
  http.post(`${API_BASE_URL}/api/v1/query`, () =>
    HttpResponse.json(queryResponse),
  ),
);

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

describe("getPapers", () => {
  it("returns the paginated paper list", async () => {
    const result = await getPapers({ page: 1, page_size: 20 });
    expect(result).toEqual(paperListResponse);
  });

  it("passes filters through as query params", async () => {
    const result = await getPapers({ venue: "nowhere" });
    expect(result.items).toEqual([]);
    expect(result.total).toBe(0);
  });
});

describe("getPaper", () => {
  it("returns a single paper's detail shape", async () => {
    const result = await getPaper(1);
    expect(result).toEqual(paperDetailResponse);
  });

  it("throws ApiError with the response detail on 404", async () => {
    await expect(getPaper(404)).rejects.toMatchObject(
      new ApiError("Paper not found", 404),
    );
  });
});

describe("postQuery", () => {
  it("returns the non-streaming query response shape", async () => {
    const result = await postQuery("What is self-attention?");
    expect(result).toEqual(queryResponse);
  });

  it("sends no Authorization header when no access token is given", async () => {
    let seenAuthHeader: string | null = null;
    server.use(
      http.post(`${API_BASE_URL}/api/v1/query`, ({ request }) => {
        seenAuthHeader = request.headers.get("Authorization");
        return HttpResponse.json(queryResponse);
      }),
    );

    await postQuery("What is self-attention?");
    expect(seenAuthHeader).toBeNull();
  });

  it("attaches Authorization: Bearer <token> when an access token is given", async () => {
    let seenAuthHeader: string | null = null;
    server.use(
      http.post(`${API_BASE_URL}/api/v1/query`, ({ request }) => {
        seenAuthHeader = request.headers.get("Authorization");
        return HttpResponse.json(queryResponse);
      }),
    );

    await postQuery("What is self-attention?", undefined, "test-access-token");
    expect(seenAuthHeader).toBe("Bearer test-access-token");
  });

  it("sends bounded conversation history when provided", async () => {
    let seenBody: unknown = null;
    server.use(
      http.post(`${API_BASE_URL}/api/v1/query`, async ({ request }) => {
        seenBody = await request.json();
        return HttpResponse.json(queryResponse);
      }),
    );

    await postQuery(
      "What about its memory usage?",
      undefined,
      undefined,
      "session-1",
      [
        { role: "user", content: "Which method has the lowest latency?" },
        { role: "assistant", content: "Linear Attention has the lowest latency." },
      ],
    );

    expect(seenBody).toMatchObject({
      query: "What about its memory usage?",
      conversation: [
        { role: "user", content: "Which method has the lowest latency?" },
        { role: "assistant", content: "Linear Attention has the lowest latency." },
      ],
    });
  });
});
