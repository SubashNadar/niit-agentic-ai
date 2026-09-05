import { ChatWorkspace } from "@/components/ChatWorkspace";
import { AuthGate } from "@/components/AuthGate";

export default function AskPage() {
  return (
    <AuthGate>
      <div className="flex flex-col gap-8">
        <div className="flex flex-col gap-2 border-b-4 border-ink pb-6">
          <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
            The research desk
          </span>
          <h1 className="font-[family-name:var(--font-display)] text-4xl font-black italic tracking-tight text-ink sm:text-5xl">
            Ask the corpus
          </h1>
          <p className="max-w-2xl text-sm text-ink-soft">
            Every answer streams live from routing decision through retrieval,
            generation, and citation verification — so you see the guardrails
            working, not just the final text.
          </p>
        </div>
        <ChatWorkspace />
      </div>
    </AuthGate>
  );
}
