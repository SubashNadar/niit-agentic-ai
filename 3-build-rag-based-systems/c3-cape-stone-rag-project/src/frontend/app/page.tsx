import { QueryChat } from "@/components/QueryChat";

export default function HomePage() {
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50 sm:text-3xl">
          Ask the corpus
        </h1>
        <p className="max-w-2xl text-sm text-slate-500 dark:text-slate-400">
          Every answer streams live from routing decision through retrieval,
          generation, and citation verification — so you see the guardrails
          working, not just the final text.
        </p>
      </div>
      <QueryChat />
    </div>
  );
}
