"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { LogIn, Sparkles } from "lucide-react";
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
    <section
      className="relative flex min-h-[calc(100vh-3.5rem)] flex-1 items-center justify-center overflow-hidden bg-bg px-6"
      style={{
        backgroundImage:
          "radial-gradient(ellipse 1100px 650px at 50% -10%, var(--color-accent-soft), transparent 60%)",
      }}
    >
      <div className="relative z-10 w-full max-w-sm text-center">
        <div className="mx-auto mb-6 flex h-14 w-14 items-center justify-center rounded-2xl bg-[linear-gradient(155deg,var(--color-accent),#a8541c)] shadow-lg">
          <Sparkles aria-hidden="true" className="h-7 w-7 text-accent-ink" />
        </div>

        <h1 className="font-[family-name:var(--font-display)] text-2xl font-bold tracking-tight text-ink">
          ResearchHub
        </h1>
        <p className="mt-2.5 text-sm text-ink-soft">
          Ask questions over your papers with hybrid retrieval, citation
          guardrails, and full pipeline transparency.
        </p>

        <div className="mt-8">
          <button
            type="button"
            onClick={handleLogin}
            disabled={!authReady || auth0?.isLoading}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-lg border border-border-strong bg-surface-2 text-sm font-semibold text-ink transition hover:bg-surface disabled:cursor-not-allowed disabled:text-ink-faint"
          >
            <LogIn aria-hidden="true" className="h-4 w-4" />
            {auth0?.isLoading ? "Preparing secure login…" : "Log in with Auth0"}
          </button>
        </div>

        <p className="mt-8 font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-ink-faint">
          Hybrid retrieval · Source grounded · Guardrail verified
        </p>
      </div>
    </section>
  );
}
