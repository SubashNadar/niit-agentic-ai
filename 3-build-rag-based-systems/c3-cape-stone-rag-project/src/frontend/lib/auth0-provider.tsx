"use client";

import type { ReactNode } from "react";
import { Auth0Provider } from "@auth0/auth0-react";

/**
 * specs/003-auth0-access-tier: client-side-only SPA config (PKCE flow), no client
 * secret involved anywhere — see research.md item 3 for why @auth0/auth0-react was
 * chosen over the Next.js-integrated SDK (this app has no server-side session
 * routes elsewhere, and this keeps it that way).
 *
 * When NEXT_PUBLIC_AUTH0_DOMAIN/CLIENT_ID aren't set, renders children unwrapped —
 * the app must keep working with zero Auth0 config (everyone gets the offline
 * fallback), matching the same optional-by-default pattern as Azure OpenAI.
 */
export function Auth0ProviderWithConfig({ children }: { children: ReactNode }) {
  const domain = process.env.NEXT_PUBLIC_AUTH0_DOMAIN;
  const clientId = process.env.NEXT_PUBLIC_AUTH0_CLIENT_ID;
  const audience = process.env.NEXT_PUBLIC_AUTH0_AUDIENCE;

  if (!domain || !clientId) {
    return <>{children}</>;
  }

  return (
    <Auth0Provider
      domain={domain}
      clientId={clientId}
      authorizationParams={{
        redirect_uri:
          typeof window !== "undefined" ? window.location.origin : undefined,
        audience,
      }}
    >
      {children}
    </Auth0Provider>
  );
}
