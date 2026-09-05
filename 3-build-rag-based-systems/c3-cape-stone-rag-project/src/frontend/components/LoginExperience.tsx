"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { BookOpenCheck, LogIn, SearchCheck, ShieldCheck, Sparkles } from "lucide-react";
import { Suspense, useEffect } from "react";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";

// useSearchParams() opts this subtree into dynamic rendering and requires a Suspense
// boundary in the App Router (its absence is a hard `next build` error, not just a
// warning) — wrapped here, once, so both callers (app/page.tsx, app/login/page.tsx)
// stay simple.
export function LoginExperience() {
  return (
    <Suspense fallback={null}>
      <LoginExperienceInner />
    </Suspense>
  );
}

function LoginExperienceInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const auth0 = useOptionalAuth0();
  const authReady = Boolean(auth0);

  // AuthGate redirects here with ?returnTo=<the page the user actually wanted> (e.g.
  // /papers) — falls back to /ask, matching the pre-existing default for a plain
  // visit to /login with no prior destination.
  const returnTo = searchParams.get("returnTo") || "/ask";

  useEffect(() => {
    if (auth0?.isAuthenticated) {
      router.replace(returnTo);
    }
  }, [auth0?.isAuthenticated, returnTo, router]);

  function handleLogin() {
    void auth0?.loginWithRedirect({
      appState: { returnTo },
      authorizationParams: {
        redirect_uri:
          process.env.NEXT_PUBLIC_AUTH0_REDIRECT_URI ??
          (typeof window !== "undefined" ? window.location.origin : undefined),
      },
    });
  }

  return (
    <section className="relative min-h-[calc(100vh-9.5rem)] overflow-hidden border-4 border-[#141110] bg-[#141110] text-[#f2ede1]">
      <div
        className="absolute inset-0 bg-cover bg-center opacity-60 mix-blend-luminosity"
        style={{
          backgroundImage: "url('/images/login-backdrop.png')",
          filter: "contrast(1.15) brightness(0.9)",
        }}
      />
      <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(20,17,16,0.35),rgba(20,17,16,0.55)_45%,rgba(20,17,16,0.96)_75%)]" />

      <div className="relative flex min-h-[calc(100vh-9.5rem)] flex-col">
        <div className="flex items-center justify-between border-b-2 border-[#f2ede1]/25 px-5 py-3 font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-[#f2ede1]/60 sm:px-10 lg:px-14">
          <span>№ 01 — Citation Intelligence Desk</span>
          <span className="hidden sm:inline">Est. for the seeded corpus</span>
        </div>

        <div className="grid flex-1 grid-cols-1 items-end gap-10 px-5 py-10 sm:px-10 lg:grid-cols-[1fr_380px] lg:items-center lg:px-14">
          <div className="max-w-2xl">
            <div className="mb-6 inline-flex items-center gap-2 border-2 border-[#f2ede1]/40 px-3 py-1 text-xs font-semibold uppercase tracking-[0.15em] text-[#f2ede1]/85">
              <Sparkles aria-hidden="true" className="h-3.5 w-3.5" />
              Citation intelligence workspace
            </div>
            <h1 className="max-w-xl font-[family-name:var(--font-display)] text-5xl font-black italic leading-[0.98] text-[#f2ede1] sm:text-6xl lg:text-7xl">
              ResearchHub
            </h1>
            <p className="mt-6 max-w-xl border-l-4 border-accent pl-4 text-base leading-7 text-[#f2ede1]/80 sm:text-lg">
              Enter a focused research room where every answer is routed, retrieved,
              streamed, and citation-checked before it reaches your thread.
            </p>
            <div className="mt-8 flex max-w-xl flex-wrap items-center gap-x-5 gap-y-3 font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#f2ede1]/70">
              <span className="flex items-center gap-2">
                <SearchCheck aria-hidden="true" className="h-4 w-4 text-accent" />
                Hybrid retrieval
              </span>
              <span className="text-[#f2ede1]/30">/</span>
              <span className="flex items-center gap-2">
                <BookOpenCheck aria-hidden="true" className="h-4 w-4 text-accent" />
                Paper uploads
              </span>
              <span className="text-[#f2ede1]/30">/</span>
              <span className="flex items-center gap-2">
                <ShieldCheck aria-hidden="true" className="h-4 w-4 text-accent" />
                Guardrailed citations
              </span>
            </div>
          </div>

          <div className="w-full border-4 border-[#f2ede1] bg-[#141110] p-6">
            <p className="font-[family-name:var(--font-mono)] text-[11px] font-semibold uppercase tracking-[0.2em] text-accent">
              Secure access
            </p>
            <h2 className="mt-2 font-[family-name:var(--font-display)] text-3xl font-extrabold italic text-[#f2ede1]">
              Sign in to continue
            </h2>
            <p className="mt-3 text-sm leading-6 text-[#f2ede1]/70">
              Auth0 verifies your account and returns you directly to the
              research workspace.
            </p>

            <button
              type="button"
              onClick={handleLogin}
              disabled={!authReady || auth0?.isLoading}
              className="mt-6 flex h-12 w-full items-center justify-center gap-2 border-2 border-accent bg-accent px-4 text-sm font-bold uppercase tracking-wide text-accent-ink transition hover:bg-[#f2ede1] hover:text-[#141110] disabled:cursor-not-allowed disabled:border-[#f2ede1]/30 disabled:bg-transparent disabled:text-[#f2ede1]/50"
            >
              <LogIn aria-hidden="true" className="h-4 w-4" />
              {auth0?.isLoading ? "Preparing secure login" : "Log in with Auth0"}
            </button>

            <div className="mt-6 border-t-2 border-[#f2ede1]/20 pt-4 text-xs leading-5 text-[#f2ede1]/50">
              Successful login returns you directly to Ask the corpus.
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
