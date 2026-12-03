"use client";

import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";

export function AuthGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const auth0 = useOptionalAuth0();

  useEffect(() => {
    if (!auth0 || (!auth0.isLoading && !auth0.isAuthenticated)) {
      // Carry the page the user actually wanted (e.g. /papers) through login, so
      // LoginExperience can send them back there instead of always defaulting to
      // /ask — see that component's own `returnTo` handling.
      router.replace(`/login?returnTo=${encodeURIComponent(pathname)}`);
    }
  }, [auth0, auth0?.isAuthenticated, auth0?.isLoading, pathname, router]);

  if (!auth0 || auth0.isLoading) {
    return (
      <div className="flex min-h-[420px] items-center justify-center text-sm text-ink-faint">
        Checking access...
      </div>
    );
  }

  if (!auth0.isAuthenticated) {
    return (
      <div className="flex min-h-[420px] items-center justify-center text-sm text-ink-faint">
        Redirecting to login...
      </div>
    );
  }

  return <>{children}</>;
}
