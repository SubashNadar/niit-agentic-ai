"use client";

import { useEffect, useState } from "react";
import { Pencil, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { createGuard, deleteGuard, getGuards, updateGuard } from "@/lib/api";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";
import { GuardForm } from "@/components/GuardForm";
import type { Guard, GuardInput } from "@/lib/types";

/**
 * Guards page (specs/004-graphite-workspace-redesign FR-010/FR-011/FR-012): create,
 * edit, enable/disable, and delete user-authored content rules layered on top of the
 * fixed built-in guardrails. Requires a real Auth0 login, same as SkillsPanel.
 */
export function GuardsPanel() {
  const auth0 = useOptionalAuth0();
  const [guards, setGuards] = useState<Guard[]>([]);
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
      if (!token) return { guards: [], error: null };
      try {
        const { items } = await getGuards(token);
        return { guards: items, error: null };
      } catch {
        return { guards: [], error: "Could not reach the ResearchHub API. Is the backend running?" };
      }
    }

    load().then((result) => {
      if (cancelled) return;
      setGuards(result.guards);
      setError(result.error);
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  async function handleCreate(input: GuardInput) {
    const token = await getToken();
    if (!token) throw new Error("not authenticated");
    const created = await createGuard(token, input);
    setGuards((prev) => [...prev, created]);
    setCreating(false);
  }

  async function handleEdit(guardId: string, input: GuardInput) {
    const token = await getToken();
    if (!token) throw new Error("not authenticated");
    const updated = await updateGuard(token, guardId, {
      name: input.name,
      rule: input.rule,
      behavior: input.behavior,
    });
    setGuards((prev) => prev.map((g) => (g.guard_id === updated.guard_id ? updated : g)));
    setEditingId(null);
  }

  async function handleToggle(guard: Guard) {
    const token = await getToken();
    if (!token) return;
    const updated = await updateGuard(token, guard.guard_id, { enabled: !guard.enabled });
    setGuards((prev) => prev.map((g) => (g.guard_id === updated.guard_id ? updated : g)));
  }

  async function handleDelete(guardId: string) {
    const token = await getToken();
    if (!token) return;
    await deleteGuard(token, guardId);
    setGuards((prev) => prev.filter((g) => g.guard_id !== guardId));
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2 border-b border-border pb-6">
        <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
          AI Tools
        </span>
        <h1 className="font-[family-name:var(--font-display)] text-4xl font-bold tracking-tight text-ink sm:text-5xl">
          Guards
        </h1>
        <p className="max-w-2xl text-sm text-ink-soft">
          Custom content rules evaluated on every answer, in addition to the
          system&apos;s built-in citation and accuracy checks.
        </p>
      </div>

      {!isAuthenticated ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-surface p-10 text-center">
          <ShieldCheck aria-hidden="true" className="h-6 w-6 text-accent" />
          <p className="text-sm text-ink-soft">Sign in to create and manage your Guards.</p>
        </div>
      ) : loading ? (
        <p className="text-sm text-ink-faint">Loading…</p>
      ) : (
        <div className="flex flex-col gap-4">
          {error && <p className="text-sm text-bad">{error}</p>}

          {guards.map((guard) =>
            editingId === guard.guard_id ? (
              <GuardForm
                key={guard.guard_id}
                initial={{ name: guard.name, rule: guard.rule, behavior: guard.behavior }}
                submitLabel="Save changes"
                onSubmit={(input) => handleEdit(guard.guard_id, input)}
                onCancel={() => setEditingId(null)}
              />
            ) : (
              <div
                key={guard.guard_id}
                className="flex items-start justify-between gap-4 rounded-xl border border-border bg-surface p-4"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <p className="font-semibold text-ink">{guard.name}</p>
                    <span className="rounded-full bg-surface-2 px-2 py-0.5 font-[family-name:var(--font-mono)] text-[10px] uppercase text-ink-faint">
                      {guard.behavior}
                    </span>
                  </div>
                  <p className="mt-1 font-[family-name:var(--font-mono)] text-sm text-ink-soft">
                    {guard.rule}
                  </p>
                  <p className="mt-2 font-[family-name:var(--font-mono)] text-[10.5px] uppercase tracking-wide text-ink-faint">
                    {guard.usage_count} use{guard.usage_count === 1 ? "" : "s"}
                  </p>
                </div>
                <div className="flex flex-none items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggle(guard)}
                    className={`rounded-full px-3 py-1 text-xs font-medium ${
                      guard.enabled ? "bg-good-soft text-good" : "bg-surface-2 text-ink-faint"
                    }`}
                  >
                    {guard.enabled ? "Enabled" : "Disabled"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingId(guard.guard_id)}
                    aria-label={`Edit ${guard.name}`}
                    className="rounded-lg p-1.5 text-ink-faint hover:bg-surface-2 hover:text-ink"
                  >
                    <Pencil aria-hidden="true" className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(guard.guard_id)}
                    aria-label={`Delete ${guard.name}`}
                    className="rounded-lg p-1.5 text-ink-faint hover:bg-bad-soft hover:text-bad"
                  >
                    <Trash2 aria-hidden="true" className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ),
          )}

          {guards.length === 0 && !error && (
            <p className="text-sm text-ink-faint">
              No Guards yet. Create one to enforce a custom content rule.
            </p>
          )}

          {creating ? (
            <GuardForm submitLabel="Create Guard" onSubmit={handleCreate} onCancel={() => setCreating(false)} />
          ) : (
            <button
              type="button"
              onClick={() => setCreating(true)}
              className="flex w-fit items-center gap-2 rounded-lg border border-border-strong bg-surface-2 px-4 py-2 text-sm font-semibold text-ink transition hover:bg-surface"
            >
              <Plus aria-hidden="true" className="h-4 w-4" />
              New Guard
            </button>
          )}
        </div>
      )}
    </div>
  );
}
