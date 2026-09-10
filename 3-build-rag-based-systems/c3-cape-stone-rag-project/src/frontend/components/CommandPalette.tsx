"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  BookOpen,
  LayoutGrid,
  MessagesSquare,
  ScrollText,
  Search,
  Settings as SettingsIcon,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

interface Command {
  id: string;
  label: string;
  icon: typeof BookOpen;
  href: string;
}

const COMMANDS: Command[] = [
  { id: "overview", label: "Go to Overview", icon: LayoutGrid, href: "/overview" },
  { id: "papers", label: "Go to Documents", icon: BookOpen, href: "/papers" },
  { id: "ask", label: "Go to Chats", icon: MessagesSquare, href: "/ask" },
  { id: "skills", label: "Go to Skills", icon: Sparkles, href: "/skills" },
  { id: "guards", label: "Go to Guards", icon: ShieldCheck, href: "/guards" },
  { id: "usage", label: "Go to Usage", icon: ScrollText, href: "/usage" },
  { id: "settings", label: "Go to Settings", icon: SettingsIcon, href: "/settings" },
];

/**
 * Global ⌘K / Ctrl+K command palette (specs/004-graphite-workspace-redesign
 * gap analysis) — pure navigation convenience, no backing data, per FR-017.
 */
export function CommandPalette({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? COMMANDS.filter((c) => c.label.toLowerCase().includes(q)) : COMMANDS;
  }, [query]);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  function run(command: Command) {
    router.push(command.href);
    onClose();
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setSelected((i) => Math.min(i + 1, filtered.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setSelected((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const command = filtered[selected];
      if (command) run(command);
    } else if (e.key === "Escape") {
      onClose();
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 p-6 pt-24"
      onClick={onClose}
      role="dialog"
      aria-label="Command palette"
    >
      <div
        className="w-full max-w-lg overflow-hidden rounded-xl border border-border-strong bg-surface shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 border-b border-border px-4 py-3">
          <Search aria-hidden="true" className="h-4 w-4 flex-none text-ink-faint" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelected(0);
            }}
            onKeyDown={onKeyDown}
            placeholder="Search documents, chats, commands…"
            className="min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-ink-faint"
          />
          <span className="rounded border border-border-strong bg-surface-2 px-1.5 py-0.5 font-[family-name:var(--font-mono)] text-[10px] text-ink-faint">
            Esc
          </span>
        </div>
        <div className="max-h-80 overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <p className="px-3 py-6 text-center text-sm text-ink-faint">No matching commands.</p>
          ) : (
            filtered.map((command, i) => (
              <button
                key={command.id}
                type="button"
                onClick={() => run(command)}
                onMouseEnter={() => setSelected(i)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition-colors ${
                  i === selected ? "bg-accent-soft text-accent" : "text-ink-soft"
                }`}
              >
                <command.icon
                  aria-hidden="true"
                  className={`h-4 w-4 flex-none ${i === selected ? "text-accent" : "text-ink-faint"}`}
                />
                {command.label}
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
