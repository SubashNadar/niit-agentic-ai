import type { SSEEvent, SSEEventName } from "./types";

const KNOWN_EVENTS: ReadonlySet<SSEEventName> = new Set([
  "routing_decision",
  "retrieval_started",
  "sources_retrieved",
  "token",
  "citation_verified",
  "guardrail_flag",
  "done",
]);

function isKnownEvent(name: string): name is SSEEventName {
  return KNOWN_EVENTS.has(name as SSEEventName);
}

/**
 * Parses a single blank-line-delimited SSE frame (the text between two `\n\n`
 * boundaries) into a typed SSEEvent. Frames with an unrecognized `event:` name
 * or unparsable `data:` JSON are skipped (returns null) rather than throwing,
 * so one malformed frame can't abort an otherwise-good stream.
 */
function parseFrame(frame: string): SSEEvent | null {
  let eventName: string | null = null;
  const dataLines: string[] = [];

  for (const rawLine of frame.split("\n")) {
    const line = rawLine.replace(/\r$/, "");
    if (line.startsWith("event:")) {
      eventName = line.slice("event:".length).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trim());
    }
  }

  if (!eventName || !isKnownEvent(eventName) || dataLines.length === 0) {
    return null;
  }

  try {
    const data = JSON.parse(dataLines.join("\n"));
    // The event/data pairing is trusted from the server's typed contract;
    // a runtime shape check per-event is intentionally not duplicated here.
    return { event: eventName, data } as SSEEvent;
  } catch {
    return null;
  }
}

/**
 * Decodes a UTF-8 byte stream from `fetch(...).body` and yields typed SSEEvent
 * objects as blank-line-delimited `event:`/`data:` frames complete. Used
 * because native EventSource cannot send a POST body — the backend is called
 * directly via fetch + ReadableStream instead (see STRATEGY.md §6).
 */
export async function* parseSSE(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<SSEEvent, void, unknown> {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      let boundary = buffer.indexOf("\n\n");
      while (boundary !== -1) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        const event = parseFrame(frame);
        if (event) yield event;
        boundary = buffer.indexOf("\n\n");
      }
    }

    // Flush a trailing frame that wasn't terminated by a final blank line.
    buffer += decoder.decode();
    if (buffer.trim().length > 0) {
      const event = parseFrame(buffer);
      if (event) yield event;
    }
  } finally {
    reader.releaseLock();
  }
}
