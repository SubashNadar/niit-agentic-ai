"use client";

import { useState } from "react";
import type { SkillInput } from "@/lib/types";

interface SkillFormProps {
  initial?: SkillInput;
  submitLabel: string;
  onSubmit: (input: SkillInput) => Promise<void>;
  onCancel?: () => void;
}

/** Create/edit form for a Skill (specs/004-graphite-workspace-redesign FR-007). */
export function SkillForm({ initial, submitLabel, onSubmit, onCancel }: SkillFormProps) {
  const [name, setName] = useState(initial?.name ?? "");
  const [instructions, setInstructions] = useState(initial?.instructions ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim() || !instructions.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({ name: name.trim(), instructions: instructions.trim() });
    } catch {
      setError("Could not save this Skill. Is the backend running?");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-4">
      <div>
        <label htmlFor="skill-name" className="mb-1 block text-xs font-medium text-ink-soft">
          Name
        </label>
        <input
          id="skill-name"
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Bullet-point summaries"
          className="w-full rounded-lg border border-border-strong bg-surface-2 px-3 py-2 text-sm text-ink outline-none focus:border-accent"
        />
      </div>
      <div>
        <label htmlFor="skill-instructions" className="mb-1 block text-xs font-medium text-ink-soft">
          Instructions
        </label>
        <textarea
          id="skill-instructions"
          value={instructions}
          onChange={(e) => setInstructions(e.target.value)}
          placeholder="e.g. Always summarize findings as bullet points with confidence levels."
          rows={3}
          className="w-full resize-y rounded-lg border border-border-strong bg-surface-2 px-3 py-2 font-[family-name:var(--font-mono)] text-sm text-ink outline-none focus:border-accent"
        />
      </div>
      {error && <p className="text-sm text-bad">{error}</p>}
      <div className="flex items-center gap-2">
        <button
          type="submit"
          disabled={submitting || !name.trim() || !instructions.trim()}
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
