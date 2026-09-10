"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Check, Plus, Search, Upload } from "lucide-react";
import type { Guard, Skill } from "@/lib/types";

export interface ScopeDoc {
  paper_id: number;
  title: string;
  source: "corpus" | "upload";
}

interface AttachTrayProps {
  knowledgeDocs: ScopeDoc[];
  skills: Skill[];
  guards: Guard[];
  isAuthenticated: boolean;
  selectedPaperIds: number[];
  attachedSkillIds: string[];
  attachedGuardIds: string[];
  onTogglePaper: (paperId: number) => void;
  onToggleSkill: (skillId: string) => void;
  onToggleGuard: (guardId: string) => void;
  onUploadClick: () => void;
  disabled?: boolean;
}

type Tab = "knowledge" | "skills" | "guards";

function OptionRow({ label, on, onClick }: { label: string; on: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={on}
      className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm text-ink-soft transition-colors hover:bg-surface-2 hover:text-ink"
    >
      <span
        className={`flex h-4 w-4 flex-none items-center justify-center rounded border ${
          on ? "border-accent bg-accent text-accent-ink" : "border-border-strong"
        }`}
      >
        {on && <Check aria-hidden="true" className="h-3 w-3" />}
      </span>
      <span className="truncate">{label}</span>
    </button>
  );
}

/**
 * "+" attach entry point (gap-analysis follow-up, combines mockup-comparison
 * Options 4+3): a tabbed, searchable tray for deliberate browsing (this file),
 * paired with inline "@" mention autocomplete in the composer input itself
 * (see ChatWorkspace's handleQueryChange/MentionMenu) for the fast, keyboard-
 * only path. Both write to the same selectedPaperIds/attachedSkillIds/
 * attachedGuardIds state lifted in ChatWorkspace, so either path is fully
 * interchangeable — attaching via one is immediately visible in the other.
 */
export function AttachTray({
  knowledgeDocs,
  skills,
  guards,
  isAuthenticated,
  selectedPaperIds,
  attachedSkillIds,
  attachedGuardIds,
  onTogglePaper,
  onToggleSkill,
  onToggleGuard,
  onUploadClick,
  disabled,
}: AttachTrayProps) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState<Tab>("knowledge");
  const [search, setSearch] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    function onDocClick(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const totalAttached = selectedPaperIds.length + attachedSkillIds.length + attachedGuardIds.length;
  const q = search.trim().toLowerCase();

  const filteredDocs = knowledgeDocs.filter((d) => d.title.toLowerCase().includes(q));
  const filteredSkills = skills.filter((s) => s.name.toLowerCase().includes(q));
  const filteredGuards = guards.filter((g) => g.name.toLowerCase().includes(q));

  function switchTab(next: Tab) {
    setTab(next);
    setSearch("");
  }

  const tabs: { key: Tab; label: string; count: number }[] = [
    { key: "knowledge", label: "Knowledge", count: selectedPaperIds.length },
    { key: "skills", label: "Skills", count: attachedSkillIds.length },
    { key: "guards", label: "Guards", count: attachedGuardIds.length },
  ];

  return (
    <div ref={containerRef} className="relative flex-none">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        disabled={disabled}
        title="Attach knowledge, skills, or guards (or type @ in the question)"
        aria-expanded={open}
        aria-label="Attach"
        className={`relative flex h-[30px] w-[30px] items-center justify-center rounded-lg transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${
          open || totalAttached > 0
            ? "bg-accent-soft text-accent"
            : "text-ink-faint hover:bg-accent-soft hover:text-accent"
        }`}
      >
        <Plus aria-hidden="true" className="h-4 w-4" />
        {totalAttached > 0 && !open && (
          <span className="absolute -right-1 -top-1 flex h-3.5 min-w-[14px] items-center justify-center rounded-full bg-accent px-0.5 font-[family-name:var(--font-mono)] text-[9px] font-bold text-accent-ink">
            {totalAttached}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute bottom-full left-0 z-50 mb-2 w-80 overflow-hidden rounded-xl border border-border-strong bg-surface shadow-lg">
          <div className="flex border-b border-border">
            {tabs.map((t) => (
              <button
                key={t.key}
                type="button"
                onClick={() => switchTab(t.key)}
                role="tab"
                aria-selected={tab === t.key}
                className={`flex flex-1 items-center justify-center gap-1.5 border-b-2 px-2 py-2.5 font-[family-name:var(--font-mono)] text-[10.5px] font-medium uppercase tracking-wide transition-colors ${
                  tab === t.key
                    ? "border-accent text-accent"
                    : "border-transparent text-ink-faint hover:text-ink-soft"
                }`}
              >
                {t.label}
                {t.count > 0 && <span className="text-accent">{t.count}</span>}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 border-b border-border px-3 py-2">
            <Search aria-hidden="true" className="h-3.5 w-3.5 flex-none text-ink-faint" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={`Search ${tab === "knowledge" ? "documents" : tab}…`}
              className="min-w-0 flex-1 bg-transparent text-xs text-ink outline-none placeholder:text-ink-faint"
            />
          </div>

          <div className="max-h-52 overflow-y-auto p-1.5">
            {tab === "knowledge" &&
              (filteredDocs.length === 0 ? (
                <p className="px-2.5 py-2 text-xs text-ink-faint">No matching documents.</p>
              ) : (
                filteredDocs.map((doc) => (
                  <OptionRow
                    key={`${doc.source}-${doc.paper_id}`}
                    label={doc.title}
                    on={selectedPaperIds.includes(doc.paper_id)}
                    onClick={() => onTogglePaper(doc.paper_id)}
                  />
                ))
              ))}

            {tab === "skills" &&
              (!isAuthenticated ? (
                <p className="px-2.5 py-2 text-xs text-ink-faint">Sign in to use Skills.</p>
              ) : filteredSkills.length === 0 ? (
                <div className="px-2.5 py-2 text-xs text-ink-faint">
                  No Skills yet.{" "}
                  <Link href="/skills" className="text-accent hover:underline">
                    Create one
                  </Link>
                </div>
              ) : (
                filteredSkills.map((skill) => (
                  <OptionRow
                    key={skill.skill_id}
                    label={skill.name}
                    on={attachedSkillIds.includes(skill.skill_id)}
                    onClick={() => onToggleSkill(skill.skill_id)}
                  />
                ))
              ))}

            {tab === "guards" &&
              (!isAuthenticated ? (
                <p className="px-2.5 py-2 text-xs text-ink-faint">Sign in to use Guards.</p>
              ) : filteredGuards.length === 0 ? (
                <div className="px-2.5 py-2 text-xs text-ink-faint">
                  No Guards yet.{" "}
                  <Link href="/guards" className="text-accent hover:underline">
                    Create one
                  </Link>
                </div>
              ) : (
                filteredGuards.map((guard) => (
                  <OptionRow
                    key={guard.guard_id}
                    label={guard.name}
                    on={attachedGuardIds.includes(guard.guard_id)}
                    onClick={() => onToggleGuard(guard.guard_id)}
                  />
                ))
              ))}
          </div>

          {tab === "knowledge" && (
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                onUploadClick();
              }}
              className="flex w-full items-center gap-2 border-t border-border px-3 py-2.5 text-left text-xs font-medium text-ink-faint transition-colors hover:bg-surface-2 hover:text-accent"
            >
              <Upload aria-hidden="true" className="h-3.5 w-3.5" />
              Add files to this session
            </button>
          )}
        </div>
      )}
    </div>
  );
}
