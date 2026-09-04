"use client";

import { useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";

export function AuthGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const auth0 = useOptionalAuth0();

  useEffect(() => {
    if (!auth0 || (!auth0.isLoading && !auth0.isAuthenticated)) {
      router.replace("/login");
    }
  }, [auth0, auth0?.isAuthenticated, auth0?.isLoading, router]);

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
