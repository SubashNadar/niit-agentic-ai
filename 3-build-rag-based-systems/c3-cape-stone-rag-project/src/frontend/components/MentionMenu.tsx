"use client";

import { BookOpen, ShieldCheck, Sparkles, Upload } from "lucide-react";

export interface MentionItem {
  kind: "paper" | "skill" | "guard" | "upload";
  id: string;
  label: string;
}

export interface MentionGroup {
  label: string;
  items: MentionItem[];
}

interface MentionMenuProps {
  groups: MentionGroup[];
  highlightedKey: string | null;
  onSelect: (item: MentionItem) => void;
}

const KIND_ICON = {
  paper: BookOpen,
  skill: Sparkles,
  guard: ShieldCheck,
  upload: Upload,
} as const;

export function mentionKey(item: Pick<MentionItem, "kind" | "id">): string {
  return `${item.kind}-${item.id}`;
}

/**
 * Inline "@" autocomplete for the chat composer (gap-analysis follow-up,
 * mockup-comparison Option 3): opened by ChatWorkspace when the text typed
 * before the caret ends in an unterminated "@token". Selecting a row toggles
 * the same attachment state AttachTray uses and strips the "@token" text back
 * out of the question — this is a structured attachment, not literal inline
 * markup, matching how the rest of the app tracks paper_ids/skill_ids/guard_ids.
 * onSelect uses onMouseDown (not onClick) upstream so the input's blur never
 * fires before the click is registered.
 */
export function MentionMenu({ groups, highlightedKey, onSelect }: MentionMenuProps) {
  const hasAny = groups.some((g) => g.items.length > 0);

  if (!hasAny) {
    return (
      <div className="absolute bottom-full left-10 z-50 mb-2 w-72 rounded-xl border border-border-strong bg-surface p-3 text-xs text-ink-faint shadow-lg">
        No matches.
      </div>
    );
  }

  return (
    <div
      role="listbox"
      className="absolute bottom-full left-10 z-50 mb-2 max-h-64 w-72 overflow-y-auto rounded-xl border border-border-strong bg-surface p-1.5 shadow-lg"
    >
      {groups.map((group) =>
        group.items.length === 0 ? null : (
          <div key={group.label}>
            <div className="px-2.5 pb-1 pt-2 font-[family-name:var(--font-mono)] text-[9.5px] uppercase tracking-wide text-ink-faint first:pt-1">
              {group.label}
            </div>
            {group.items.map((item) => {
              const Icon = KIND_ICON[item.kind];
              const key = mentionKey(item);
              const active = highlightedKey === key;
              return (
                <button
                  key={key}
                  type="button"
                  role="option"
                  aria-selected={active}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    onSelect(item);
                  }}
                  className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm transition-colors ${
                    active ? "bg-surface-2 text-ink" : "text-ink-soft hover:bg-surface-2 hover:text-ink"
                  }`}
                >
                  <Icon aria-hidden="true" className="h-3.5 w-3.5 flex-none text-ink-faint" />
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </div>
        ),
      )}
    </div>
  );
}
