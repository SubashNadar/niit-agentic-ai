"use client";

import { useAuth0 } from "@auth0/auth0-react";

/**
 * Login/logout control shown site-wide. When Auth0 isn't configured at all
 * (@auth0/auth0-react has no provider above it in the tree, see
 * lib/auth0-provider.tsx), useAuth0() throws — this component isn't rendered in
 * that case (see app/layout.tsx), so the rest of the app never depends on it.
 */
export function AuthStatus() {
  const { isAuthenticated, isLoading, user, loginWithRedirect, logout } =
    useAuth0();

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
      <span className="hidden text-ink-faint sm:inline">
        Log in for AI-powered answers
      </span>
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
