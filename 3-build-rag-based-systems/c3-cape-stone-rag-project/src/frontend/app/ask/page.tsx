import { ChatWorkspace } from "@/components/ChatWorkspace";
import { AuthGate } from "@/components/AuthGate";

export default function AskPage() {
  return (
    <AuthGate>
      <div className="flex flex-col gap-8">
        <div className="flex flex-col gap-2">
          <h1 className="font-[family-name:var(--font-display)] text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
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
