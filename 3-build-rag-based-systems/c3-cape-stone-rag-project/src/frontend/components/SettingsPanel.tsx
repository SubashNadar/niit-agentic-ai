"use client";

import { useState } from "react";
import { applyBodyFont, getBodyFont, type BodyFont } from "@/lib/appearance";

const FONT_OPTIONS: { id: BodyFont; label: string; sample: string }[] = [
  { id: "sans", label: "IBM Plex Sans (default)", sample: "The quick brown fox" },
  { id: "mono", label: "JetBrains Mono", sample: "The quick brown fox" },
];

export function SettingsPanel() {
  const [font, setFont] = useState<BodyFont>(() => getBodyFont());

  function pick(next: BodyFont) {
    setFont(next);
    applyBodyFont(next);
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2 border-b border-border pb-6">
        <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
          Workspace
        </span>
        <h1 className="font-[family-name:var(--font-display)] text-4xl font-bold tracking-tight text-ink sm:text-5xl">
          Settings
        </h1>
        <p className="max-w-2xl text-sm text-ink-soft">
          Workspace preferences remembered on this device.
        </p>
      </div>

      <section className="max-w-xl rounded-xl border border-border bg-surface p-5">
        <h2 className="font-[family-name:var(--font-display)] text-base font-semibold text-ink">
          Theme
        </h2>
        <p className="mt-1 text-sm text-ink-soft">
          ResearchHub currently ships one workspace theme, Graphite, for every visitor.
        </p>
        <div className="mt-3 flex items-center gap-2 rounded-lg border border-accent bg-accent-soft px-3 py-2 text-sm font-medium text-accent">
          Graphite (default)
        </div>
      </section>

      <section className="max-w-xl rounded-xl border border-border bg-surface p-5">
        <h2 className="font-[family-name:var(--font-display)] text-base font-semibold text-ink">
          Body typeface
        </h2>
        <p className="mt-1 text-sm text-ink-soft">
          Applies immediately and is remembered on this device (FR-016).
        </p>
        <div className="mt-3 flex flex-col gap-2">
          {FONT_OPTIONS.map((option) => (
            <button
              key={option.id}
              type="button"
              onClick={() => pick(option.id)}
              className={`flex items-center justify-between rounded-lg border px-3 py-2.5 text-left text-sm transition-colors ${
                font === option.id
                  ? "border-accent bg-accent-soft text-accent"
                  : "border-border bg-surface-2 text-ink-soft hover:text-ink"
              }`}
            >
              <span className="font-medium">{option.label}</span>
              <span
                className={option.id === "mono" ? "font-[family-name:var(--font-mono)]" : ""}
              >
                {option.sample}
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
