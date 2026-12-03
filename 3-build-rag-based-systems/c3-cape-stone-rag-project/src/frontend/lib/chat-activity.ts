// specs/004-graphite-workspace-redesign: chat history has no backend persistence today
// (research.md #4) — this is the honest, device-local count FR-003's sidebar badge and
// the Overview page read, kept in sync with ChatWorkspace's own session list via
// localStorage + a same-tab custom event (the native `storage` event only fires in
// *other* tabs/windows, never the one that made the change).
const STORAGE_KEY = "researchhub_chat_count";
const CHANGE_EVENT = "researchhub:chat-count-changed";

export function getChatCount(): number {
  if (typeof window === "undefined") return 0;
  const raw = window.localStorage.getItem(STORAGE_KEY);
  const parsed = raw ? Number.parseInt(raw, 10) : 0;
  return Number.isFinite(parsed) ? parsed : 0;
}

export function setChatCount(count: number): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_KEY, String(count));
  window.dispatchEvent(new CustomEvent(CHANGE_EVENT, { detail: count }));
}

export function subscribeToChatCount(onChange: (count: number) => void): () => void {
  if (typeof window === "undefined") return () => {};
  const handleCustom = (event: Event) => onChange((event as CustomEvent<number>).detail);
  const handleStorage = (event: StorageEvent) => {
    if (event.key === STORAGE_KEY) onChange(getChatCount());
  };
  window.addEventListener(CHANGE_EVENT, handleCustom);
  window.addEventListener("storage", handleStorage);
  return () => {
    window.removeEventListener(CHANGE_EVENT, handleCustom);
    window.removeEventListener("storage", handleStorage);
  };
}
