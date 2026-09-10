"use client";

import { useState } from "react";
import type { GuardBehavior, GuardInput } from "@/lib/types";

interface GuardFormProps {
  initial?: GuardInput;
  submitLabel: string;
  onSubmit: (input: GuardInput) => Promise<void>;
  onCancel?: () => void;
}

/** Create/edit form for a Guard (specs/004-graphite-workspace-redesign FR-010). */
export function GuardForm({ initial, submitLabel, onSubmit, onCancel }: GuardFormProps) {
  const [name, setName] = useState(initial?.name ?? "");
  const [rule, setRule] = useState(initial?.rule ?? "");
  const [behavior, setBehavior] = useState<GuardBehavior>(initial?.behavior ?? "refuse");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim() || !rule.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({ name: name.trim(), rule: rule.trim(), behavior });
    } catch {
      setError("Could not save this Guard. Is the backend running?");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-4">
      <div>
        <label htmlFor="guard-name" className="mb-1 block text-xs font-medium text-ink-soft">
          Name
        </label>
        <input
          id="guard-name"
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. No funding speculation"
          className="w-full rounded-lg border border-border-strong bg-surface-2 px-3 py-2 text-sm text-ink outline-none focus:border-accent"
        />
      </div>
      <div>
        <label htmlFor="guard-rule" className="mb-1 block text-xs font-medium text-ink-soft">
          Rule
        </label>
        <textarea
          id="guard-rule"
          value={rule}
          onChange={(e) => setRule(e.target.value)}
          placeholder="e.g. Never speculate about a paper's funding source."
          rows={2}
          className="w-full resize-y rounded-lg border border-border-strong bg-surface-2 px-3 py-2 font-[family-name:var(--font-mono)] text-sm text-ink outline-none focus:border-accent"
        />
      </div>
      <div>
        <span className="mb-1 block text-xs font-medium text-ink-soft">Behavior</span>
        <div className="flex gap-2">
          {(["refuse", "warn"] as const).map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setBehavior(option)}
              aria-pressed={behavior === option}
              className={`rounded-lg border px-3 py-1.5 text-sm font-medium capitalize transition-colors ${
                behavior === option
                  ? "border-accent bg-accent-soft text-accent"
                  : "border-border text-ink-soft hover:text-ink"
              }`}
            >
              {option}
            </button>
          ))}
        </div>
      </div>
      {error && <p className="text-sm text-bad">{error}</p>}
      <div className="flex items-center gap-2">
        <button
          type="submit"
          disabled={submitting || !name.trim() || !rule.trim()}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-ink transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitLabel}
        </button>
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg px-4 py-2 text-sm font-medium text-ink-soft hover:text-ink"
          >
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
