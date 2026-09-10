"use client";

import { useEffect, useState } from "react";
import { Pencil, Plus, Sparkles, Trash2 } from "lucide-react";
import { createSkill, deleteSkill, getSkills, updateSkill } from "@/lib/api";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";
import type { Skill, SkillInput } from "@/lib/types";
import { SkillForm } from "@/components/SkillForm";

/**
 * Skills page (specs/004-graphite-workspace-redesign FR-007/FR-008/FR-009): create,
 * edit, enable/disable, and delete user-authored generation instructions. Requires a
 * real Auth0 login (the backend's CurrentUser gate is fail-closed, unlike every other
 * endpoint) — shown honestly rather than silently rendering an empty list.
 */
export function SkillsPanel() {
  const auth0 = useOptionalAuth0();
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isAuthenticated = Boolean(auth0?.isAuthenticated);

  async function getToken(): Promise<string | undefined> {
    if (!auth0?.isAuthenticated) return undefined;
    try {
      return await auth0.getAccessTokenSilently();
    } catch {
      return undefined;
    }
  }

  useEffect(() => {
    let cancelled = false;

    async function load() {
      const token = await getToken();
      if (!token) return { skills: [], error: null };
      try {
        const { items } = await getSkills(token);
        return { skills: items, error: null };
      } catch {
        return { skills: [], error: "Could not reach the ResearchHub API. Is the backend running?" };
      }
    }

    load().then((result) => {
      if (cancelled) return;
      setSkills(result.skills);
      setError(result.error);
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  async function handleCreate(input: SkillInput) {
    const token = await getToken();
    if (!token) throw new Error("not authenticated");
    const created = await createSkill(token, input);
    setSkills((prev) => [...prev, created]);
    setCreating(false);
  }

  async function handleEdit(skillId: string, input: SkillInput) {
    const token = await getToken();
    if (!token) throw new Error("not authenticated");
    const updated = await updateSkill(token, skillId, {
      name: input.name,
      instructions: input.instructions,
    });
    setSkills((prev) => prev.map((s) => (s.skill_id === updated.skill_id ? updated : s)));
    setEditingId(null);
  }

  async function handleToggle(skill: Skill) {
    const token = await getToken();
    if (!token) return;
    const updated = await updateSkill(token, skill.skill_id, { enabled: !skill.enabled });
    setSkills((prev) => prev.map((s) => (s.skill_id === updated.skill_id ? updated : s)));
  }

  async function handleDelete(skillId: string) {
    const token = await getToken();
    if (!token) return;
    await deleteSkill(token, skillId);
    setSkills((prev) => prev.filter((s) => s.skill_id !== skillId));
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2 border-b border-border pb-6">
        <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
          AI Tools
        </span>
        <h1 className="font-[family-name:var(--font-display)] text-4xl font-bold tracking-tight text-ink sm:text-5xl">
          Skills
        </h1>
        <p className="max-w-2xl text-sm text-ink-soft">
          Reusable instructions you can attach to a chat, applied to how answers in that
          chat are generated.
        </p>
      </div>

      {!isAuthenticated ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-surface p-10 text-center">
          <Sparkles aria-hidden="true" className="h-6 w-6 text-accent" />
          <p className="text-sm text-ink-soft">Sign in to create and manage your Skills.</p>
        </div>
      ) : loading ? (
        <p className="text-sm text-ink-faint">Loading…</p>
      ) : (
        <div className="flex flex-col gap-4">
          {error && <p className="text-sm text-bad">{error}</p>}

          {skills.map((skill) =>
            editingId === skill.skill_id ? (
              <SkillForm
                key={skill.skill_id}
                initial={{ name: skill.name, instructions: skill.instructions }}
                submitLabel="Save changes"
                onSubmit={(input) => handleEdit(skill.skill_id, input)}
                onCancel={() => setEditingId(null)}
              />
            ) : (
              <div
                key={skill.skill_id}
                className="flex items-start justify-between gap-4 rounded-xl border border-border bg-surface p-4"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-ink">{skill.name}</p>
                  <p className="mt-1 font-[family-name:var(--font-mono)] text-sm text-ink-soft">
                    {skill.instructions}
                  </p>
                  <p className="mt-2 font-[family-name:var(--font-mono)] text-[10.5px] uppercase tracking-wide text-ink-faint">
                    {skill.usage_count} use{skill.usage_count === 1 ? "" : "s"}
                  </p>
                </div>
                <div className="flex flex-none items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggle(skill)}
                    className={`rounded-full px-3 py-1 text-xs font-medium ${
                      skill.enabled ? "bg-good-soft text-good" : "bg-surface-2 text-ink-faint"
                    }`}
                  >
                    {skill.enabled ? "Enabled" : "Disabled"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingId(skill.skill_id)}
                    aria-label={`Edit ${skill.name}`}
                    className="rounded-lg p-1.5 text-ink-faint hover:bg-surface-2 hover:text-ink"
                  >
                    <Pencil aria-hidden="true" className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(skill.skill_id)}
                    aria-label={`Delete ${skill.name}`}
                    className="rounded-lg p-1.5 text-ink-faint hover:bg-bad-soft hover:text-bad"
                  >
                    <Trash2 aria-hidden="true" className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ),
          )}

          {skills.length === 0 && !error && (
            <p className="text-sm text-ink-faint">
              No Skills yet. Create one to give the assistant a reusable instruction.
            </p>
          )}

          {creating ? (
            <SkillForm submitLabel="Create Skill" onSubmit={handleCreate} onCancel={() => setCreating(false)} />
          ) : (
            <button
              type="button"
              onClick={() => setCreating(true)}
              className="flex w-fit items-center gap-2 rounded-lg border border-border-strong bg-surface-2 px-4 py-2 text-sm font-semibold text-ink transition hover:bg-surface"
            >
              <Plus aria-hidden="true" className="h-4 w-4" />
              New Skill
            </button>
          )}
        </div>
      )}
    </div>
  );
}
