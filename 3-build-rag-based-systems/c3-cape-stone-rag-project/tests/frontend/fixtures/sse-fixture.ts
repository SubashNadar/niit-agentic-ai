import type { SSEEvent } from "@/lib/types";

/**
 * Raw SSE wire text for the canonical 7-event query-stream sequence from
 * STRATEGY.md §6, in order: routing_decision, retrieval_started,
 * sources_retrieved, token, citation_verified, guardrail_flag, done.
 */
export const SSE_FIXTURE_TEXT = [
  'event: routing_decision\ndata: {"route":"HYBRID","confidence":0.82}\n\n',
  'event: retrieval_started\ndata: {"candidate_papers":14}\n\n',
  'event: sources_retrieved\ndata: {"sources":[{"paper_id":1,"title":"Attention Is All You Need","score":0.93}]}\n\n',
  'event: token\ndata: {"text":"Recent work on transformer efficiency..."}\n\n',
  'event: citation_verified\ndata: {"claim":"Transformers scale better than RNNs.","node_id":"chunk-42","status":"confirmed"}\n\n',
  'event: guardrail_flag\ndata: {"claim":"FlashAttention reduces memory by 90%.","status":"unverified"}\n\n',
  'event: done\ndata: {"final_confidence":0.91,"answer_mode":"full_ai","context_tokens":700,"guardrails":[{"name":"citation_grounding","passed":true,"detail":"0/1 citations unverified","behavior":null}]}\n\n',
].join("");

/** The typed events parseSSE should yield for SSE_FIXTURE_TEXT, in order. */
export const SSE_FIXTURE_EVENTS: SSEEvent[] = [
  { event: "routing_decision", data: { route: "HYBRID", confidence: 0.82 } },
  { event: "retrieval_started", data: { candidate_papers: 14 } },
  {
    event: "sources_retrieved",
    data: {
      sources: [
        { paper_id: 1, title: "Attention Is All You Need", score: 0.93 },
      ],
    },
  },
  {
    event: "token",
    data: { text: "Recent work on transformer efficiency..." },
  },
  {
    event: "citation_verified",
    data: {
      claim: "Transformers scale better than RNNs.",
      node_id: "chunk-42",
      status: "confirmed",
    },
  },
  {
    event: "guardrail_flag",
    data: {
      claim: "FlashAttention reduces memory by 90%.",
      status: "unverified",
    },
  },
  {
    event: "done",
    data: {
      final_confidence: 0.91,
      answer_mode: "full_ai",
      context_tokens: 700,
      guardrails: [
        { name: "citation_grounding", passed: true, detail: "0/1 citations unverified", behavior: null },
      ],
    },
  },
];

/**
 * Builds a ReadableStream<Uint8Array> from `text`, split into arbitrary
 * byte-sized chunks (default 17) to exercise parseSSE's buffering across
 * reads that don't align with frame boundaries — the realistic case for a
 * network stream.
 */
export function textToByteStream(
  text: string,
  chunkSize = 17,
): ReadableStream<Uint8Array> {
  const bytes = new TextEncoder().encode(text);
  let offset = 0;
  return new ReadableStream<Uint8Array>({
    pull(controller) {
      if (offset >= bytes.length) {
        controller.close();
        return;
      }
      const end = Math.min(offset + chunkSize, bytes.length);
      controller.enqueue(bytes.slice(offset, end));
      offset = end;
    },
  });
}
