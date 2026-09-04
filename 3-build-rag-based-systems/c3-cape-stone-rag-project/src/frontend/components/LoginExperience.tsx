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
    <section className="relative min-h-[calc(100vh-9.5rem)] overflow-hidden rounded-lg border border-border bg-ink text-white shadow-2xl">
      <div
        className="absolute inset-0 bg-cover bg-center"
        style={{ backgroundImage: "url('/images/login-backdrop.png')" }}
      />
      <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(3,10,10,0.20),rgba(3,10,10,0.42)_42%,rgba(3,10,10,0.92)_72%)]" />
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_22%_22%,rgba(45,212,191,0.20),transparent_28%),linear-gradient(180deg,rgba(3,10,10,0.10),rgba(3,10,10,0.54))]" />

      <div className="relative grid min-h-[calc(100vh-9.5rem)] grid-cols-1 items-center gap-10 px-5 py-8 sm:px-10 lg:grid-cols-[1fr_380px] lg:px-14">
        <div className="max-w-2xl self-end pb-6 lg:self-center lg:pb-0">
          <div className="mb-5 inline-flex items-center gap-2 rounded-md border border-white/20 bg-white/10 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-teal-100 backdrop-blur">
            <Sparkles aria-hidden="true" className="h-3.5 w-3.5" />
            Citation intelligence workspace
          </div>
          <h1 className="max-w-xl font-[family-name:var(--font-display)] text-4xl font-extrabold leading-[1.02] text-white sm:text-5xl lg:text-6xl">
            ResearchHub
          </h1>
          <p className="mt-5 max-w-xl text-base leading-7 text-teal-50/85 sm:text-lg">
            Enter a focused research room where every answer is routed, retrieved,
            streamed, and citation-checked before it reaches your thread.
          </p>
          <div className="mt-8 grid max-w-xl grid-cols-1 gap-3 text-sm text-teal-50/80 sm:grid-cols-3">
            <div className="flex items-center gap-2">
              <SearchCheck aria-hidden="true" className="h-4 w-4 text-teal-200" />
              Hybrid retrieval
            </div>
            <div className="flex items-center gap-2">
              <BookOpenCheck aria-hidden="true" className="h-4 w-4 text-teal-200" />
              Paper uploads
            </div>
            <div className="flex items-center gap-2">
              <ShieldCheck aria-hidden="true" className="h-4 w-4 text-teal-200" />
              Guardrailed citations
            </div>
          </div>
        </div>

        <div className="w-full rounded-lg border border-white/16 bg-[#061112]/82 p-5 shadow-2xl backdrop-blur-md sm:p-6">
          <div className="mb-7">
            <p className="font-[family-name:var(--font-mono)] text-[11px] font-semibold uppercase tracking-wide text-teal-200">
              Secure access
            </p>
            <h2 className="mt-2 font-[family-name:var(--font-display)] text-2xl font-extrabold text-white">
              Sign in to continue
            </h2>
            <p className="mt-2 text-sm leading-6 text-teal-50/70">
              Auth0 verifies your account and returns you directly to the
              research workspace.
            </p>
          </div>

          <button
            type="button"
            onClick={handleLogin}
            disabled={!authReady || auth0?.isLoading}
            className="flex h-12 w-full items-center justify-center gap-2 rounded-md bg-teal-300 px-4 text-sm font-bold text-[#041616] shadow-lg shadow-teal-950/40 transition hover:bg-teal-200 disabled:cursor-not-allowed disabled:bg-white/20 disabled:text-white/60"
          >
            <LogIn aria-hidden="true" className="h-4 w-4" />
            {auth0?.isLoading ? "Preparing secure login" : "Log in with Auth0"}
          </button>

          <div className="mt-6 border-t border-white/12 pt-4 text-xs leading-5 text-teal-50/56">
            Successful login returns you directly to Ask the corpus.
          </div>
        </div>
      </div>
    </section>
  );
}
