// src/apiService.ts

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

type StreamCallback = (event: { text?: string; done?: boolean; error?: string }) => void;

export async function streamChatMessage(
	input: string,
	sessionId: string,
	onMessage: StreamCallback
) {
	const resp = await fetch(`${API_BASE}/chat`, {
		method: "POST",
		headers: { "Content-Type": "application/json" },
		body: JSON.stringify({ input, session_id: sessionId }),
	});

	if (!resp.ok || !resp.body) {
		const text = await resp.text().catch(() => "");
		onMessage({ error: `HTTP ${resp.status}: ${text}` });
		return;
	}

	const reader = resp.body.getReader();
	const decoder = new TextDecoder();
	let buffer = "";

	try {
		while (true) {
			const { value, done } = await reader.read();
			if (done) break;
			buffer += decoder.decode(value, { stream: true });

			// SSE messages are separated by a blank line
			const parts = buffer.split("\n\n");
			buffer = parts.pop() || "";

			for (const part of parts) {
				const line = part.trim();
				if (!line) continue;
				if (!line.startsWith("data:")) continue;
				const data = line.replace(/^data:\s*/i, "").trim();
				if (data === "[DONE]") {
					onMessage({ done: true });
					return;
				}
				if (data.startsWith("Error:")) {
					onMessage({ error: data });
					return;
				}
				onMessage({ text: data });
			}
		}

		// Process any remaining buffer
		if (buffer.trim()) {
			const lines = buffer.split("\n\n");
			for (const l of lines) {
				const line = l.trim();
				if (!line.startsWith("data:")) continue;
				const data = line.replace(/^data:\s*/i, "").trim();
				if (data === "[DONE]") {
					onMessage({ done: true });
					return;
				}
				onMessage({ text: data });
			}
		}

		onMessage({ done: true });
	} catch (err: any) {
		onMessage({ error: String(err) });
	} finally {
		try {
			reader.cancel();
		} catch (_) {
			/* ignore */
		}
	}
}