"use client";

import { X } from "lucide-react";

const SHORTCUTS: [string, string][] = [
  ["⌘K / Ctrl+K", "Open command palette"],
  ["Enter", "Send a question"],
  ["Shift+Enter", "New line in the question box"],
  ["Esc", "Close a dialog"],
];

/** Keyboard-shortcuts reference modal (specs/004-graphite-workspace-redesign
 * gap analysis) — pure UI convenience, per FR-017. */
export function ShortcutsModal({ onClose }: { onClose: () => void }) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6"
      onClick={onClose}
      role="dialog"
      aria-label="Keyboard shortcuts"
    >
      <div
        className="w-full max-w-sm rounded-xl border border-border-strong bg-surface p-5 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-[family-name:var(--font-display)] text-base font-semibold text-ink">
            Keyboard shortcuts
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-ink-faint hover:bg-surface-2 hover:text-ink"
          >
            <X aria-hidden="true" className="h-4 w-4" />
          </button>
        </div>
        <dl className="flex flex-col gap-2">
          {SHORTCUTS.map(([keys, label]) => (
            <div key={keys} className="flex items-center justify-between text-sm">
              <dt className="text-ink-soft">{label}</dt>
              <dd className="rounded border border-border-strong bg-surface-2 px-2 py-0.5 font-[family-name:var(--font-mono)] text-[11px] text-ink">
                {keys}
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  );
}
