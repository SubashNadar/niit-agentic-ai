const STORAGE_KEY = "researchhub_session_id";

/**
 * Get-or-create an opaque browser session id, persisted in localStorage —
 * specs/002-user-paper-upload, research.md item 3. This is the `X-Session-Id`
 * value that scopes uploaded papers (and query retrieval over them) to this
 * browser; it is not an account, not sent anywhere but this app's own backend,
 * and a new browser/device/cleared-storage simply starts with none.
 */
export function getSessionId(): string {
  if (typeof window === "undefined") return "";

  try {
    const existing = window.localStorage.getItem(STORAGE_KEY);
    if (existing) return existing;

    const generated =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `sess-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    window.localStorage.setItem(STORAGE_KEY, generated);
    return generated;
  } catch {
    // localStorage unavailable (private browsing, blocked site data, etc.) — fall
    // back to an in-memory-only id for this page load rather than throwing.
    return `sess-${Date.now()}-${Math.random().toString(36).slice(2)}`;
  }
}
