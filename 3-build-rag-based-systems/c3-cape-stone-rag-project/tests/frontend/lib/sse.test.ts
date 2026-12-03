import { describe, expect, it } from "vitest";
import { parseSSE } from "@/lib/sse";
import {
  SSE_FIXTURE_EVENTS,
  SSE_FIXTURE_TEXT,
  textToByteStream,
} from "../fixtures/sse-fixture";

async function collect<T>(gen: AsyncGenerator<T>): Promise<T[]> {
  const out: T[] = [];
  for await (const item of gen) out.push(item);
  return out;
}

describe("parseSSE", () => {
  it("yields the exact typed 7-event sequence in order", async () => {
    const stream = textToByteStream(SSE_FIXTURE_TEXT);
    const events = await collect(parseSSE(stream));
    expect(events).toEqual(SSE_FIXTURE_EVENTS);
  });

  it("yields the same events regardless of chunk boundaries", async () => {
    // Byte chunks that deliberately split mid-frame (chunk size 3) to prove
    // the buffering logic doesn't depend on frames arriving intact.
    const stream = textToByteStream(SSE_FIXTURE_TEXT, 3);
    const events = await collect(parseSSE(stream));
    expect(events).toEqual(SSE_FIXTURE_EVENTS);
  });

  it("yields a single well-formed frame with no trailing blank line", async () => {
    const stream = textToByteStream(
      'event: done\ndata: {"final_confidence":0.5}',
    );
    const events = await collect(parseSSE(stream));
    expect(events).toEqual([{ event: "done", data: { final_confidence: 0.5 } }]);
  });

  it("skips frames with an unknown event name", async () => {
    const stream = textToByteStream(
      'event: mystery\ndata: {"foo":"bar"}\n\nevent: done\ndata: {"final_confidence":1}\n\n',
    );
    const events = await collect(parseSSE(stream));
    expect(events).toEqual([{ event: "done", data: { final_confidence: 1 } }]);
  });

  it("skips frames with unparsable JSON data", async () => {
    const stream = textToByteStream(
      "event: done\ndata: not-json\n\n" +
        'event: done\ndata: {"final_confidence":1}\n\n',
    );
    const events = await collect(parseSSE(stream));
    expect(events).toEqual([{ event: "done", data: { final_confidence: 1 } }]);
  });
});
