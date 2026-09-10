"use client";

import { X } from "lucide-react";
import type { ArchivedSession } from "@/lib/chat-session";

/** Read-only viewer for a past (handed-over) conversation, opened from
 * SessionRail's chat history list. */
export function ArchivedSessionModal({
  session,
  onClose,
}: {
  session: ArchivedSession;
  onClose: () => void;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 p-6 pt-16"
      onClick={onClose}
    >
      <div
        className="flex max-h-[80vh] w-full max-w-2xl flex-col rounded-xl border border-border-strong bg-surface shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-none items-center justify-between border-b border-border px-5 py-3">
          <div>
            <p className="font-[family-name:var(--font-display)] text-base font-semibold text-ink">
              Archived conversation
            </p>
            <p className="font-[family-name:var(--font-mono)] text-[11px] text-ink-faint">
              {session.exchanges.length} question{session.exchanges.length === 1 ? "" : "s"} ·{" "}
              {new Date(session.archivedAt).toLocaleString()}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-ink-faint hover:bg-surface-2 hover:text-ink"
          >
            <X aria-hidden="true" className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">
          <div className="flex flex-col gap-5">
            {session.exchanges.map((ex) => (
              <div key={ex.id} className="flex flex-col gap-2">
                <p className="font-medium text-ink">{ex.query}</p>
                <p className="whitespace-pre-wrap rounded-lg bg-surface-2 p-3 text-sm text-ink-soft">
                  {ex.answer || "(no answer recorded)"}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
