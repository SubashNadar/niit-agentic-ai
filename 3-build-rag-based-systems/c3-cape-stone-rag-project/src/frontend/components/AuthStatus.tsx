"use client";

import { useOptionalAuth0 } from "@/lib/use-optional-auth0";

/**
 * Login/logout control shown site-wide. Goes through useOptionalAuth0() rather
 * than useAuth0() directly because Auth0 is optional (lib/auth0-provider.tsx
 * mounts no provider when unconfigured) — this renders nothing in that case
 * instead of throwing, so the app stays usable offline per constitution.md.
 */
export function AuthStatus() {
  const auth0 = useOptionalAuth0();

  if (!auth0) {
    return null;
  }

  const { isAuthenticated, isLoading, user, loginWithRedirect, logout } =
    auth0;

  if (isLoading) {
    return <span className="text-xs text-ink-faint">…</span>;
  }

  if (isAuthenticated) {
    return (
      <div className="flex items-center gap-3 text-xs">
        <span className="text-ink-soft">
          {user?.email ?? user?.name ?? "Signed in"}
        </span>
        <button
          type="button"
          onClick={() =>
            logout({ logoutParams: { returnTo: window.location.origin } })
          }
          className="font-medium text-accent transition-colors hover:opacity-80"
        >
          Log out
        </button>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-3 text-xs">
      <button
        type="button"
        onClick={() => loginWithRedirect()}
        className="font-medium text-accent transition-colors hover:opacity-80"
      >
        Log in
      </button>
    </div>
  );
}
