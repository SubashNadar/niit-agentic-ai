// TypeScript mirror of the backend SSE event union and REST response shapes.
// MUST match src/backend/app/services/streaming/events.py exactly — see
// docs/architecture/STRATEGY.md §6 for the authoritative contract.

export type Route = "RAG" | "SQL" | "HYBRID" | "CLARIFY";
export type CitationStatus = "confirmed" | "unverified";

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
  | { event: "done"; data: { final_confidence: number } };

export type SSEEventName = SSEEvent["event"];

/** Response shape of the non-streaming POST /api/v1/query fallback endpoint. */
export interface QueryResponse {
  answer: string;
  citations: Citation[];
  confidence: number;
  route_used: Route;
  sources: Source[];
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

/** GET /api/v1/papers/{paper_id} extends Paper with citation graph titles. */
export interface PaperDetail extends Paper {
  citing_papers: string[];
  cited_papers: string[];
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
