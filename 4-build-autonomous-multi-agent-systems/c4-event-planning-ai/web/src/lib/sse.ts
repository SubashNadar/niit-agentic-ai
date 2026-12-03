// Reads a `text/event-stream` body from fetch(). Native EventSource can't send a POST body,
// so the chat endpoint is read with fetch + ReadableStream. Frame names match
// src/event_planner/streaming.py.

import type { ChatOptions } from "../types";

export type ChatEvent =
  | { event: "token"; data: { text: string } }
  | {
      event: "state";
      data: {
        status: "collecting" | "ready" | "planned";
        collected: CollectedItem[];
        missing: string[];
        ready: boolean;
        options: ChatOptions | null;
      };
    }
  | { event: "ready"; data: Record<string, never> }
  | { event: "plan_created"; data: { plan_id: string } }
  | { event: "done"; data: { conversation_id: string; status: string } };

export interface CollectedItem {
  key: string;
  label: string;
  value: string;
}

const KNOWN = new Set<ChatEvent["event"]>(["token", "state", "ready", "plan_created", "done"]);

function parseFrame(frame: string): ChatEvent | null {
  let name: string | null = null;
  const dataLines: string[] = [];
  for (const raw of frame.split("\n")) {
    const line = raw.replace(/\r$/, "");
    if (line.startsWith("event:")) name = line.slice("event:".length).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice("data:".length).trim());
  }
  if (!name || !KNOWN.has(name as ChatEvent["event"]) || dataLines.length === 0) return null;
  try {
    return { event: name, data: JSON.parse(dataLines.join("\n")) } as ChatEvent;
  } catch {
    // One malformed frame must not abort the stream.
    return null;
  }
}

export async function* parseSSE(body: ReadableStream<Uint8Array>): AsyncGenerator<ChatEvent, void, unknown> {
  const reader = body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, "\n");
      let boundary = buffer.indexOf("\n\n");
      while (boundary !== -1) {
        const event = parseFrame(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 2);
        if (event) yield event;
        boundary = buffer.indexOf("\n\n");
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) {
      const event = parseFrame(buffer);
      if (event) yield event;
    }
  } finally {
    reader.releaseLock();
  }
}
