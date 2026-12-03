"use client";

import { useAuth0 } from "@auth0/auth0-react";

/**
 * Safe wrapper for components that must render whether or not Auth0 is
 * configured. When it isn't (lib/auth0-provider.tsx renders children with no
 * Auth0Provider in that case, per constitution.md's "Auth0 is optional" scope
 * constraint), useAuth0() throws — anything rendered unconditionally (QueryChat
 * is present with or without Auth0 configured) must go through this instead of
 * calling useAuth0() directly. Always calls the hook (same position every
 * render, just may throw), so this doesn't violate the rules of hooks.
 */
export function useOptionalAuth0(): ReturnType<typeof useAuth0> | null {
  try {
    return useAuth0();
  } catch {
    return null;
  }
}
