import type { Metadata } from "next";
import Link from "next/link";
import { Archivo, JetBrains_Mono, Source_Sans_3 } from "next/font/google";
import { AuthStatus } from "@/components/AuthStatus";
import { Auth0ProviderWithConfig } from "@/lib/auth0-provider";
import "./globals.css";

// specs/003-auth0-access-tier: AuthStatus calls useAuth0(), which throws with no
// Auth0Provider above it — only mount it when Auth0 is actually configured (see
// lib/auth0-provider.tsx, which renders children unwrapped in that same case).
const AUTH0_CONFIGURED = Boolean(
  process.env.NEXT_PUBLIC_AUTH0_DOMAIN && process.env.NEXT_PUBLIC_AUTH0_CLIENT_ID,
);

// "Citation Index" theme (see globals.css) — Archivo for display type, Source Sans 3
// for body/UI, JetBrains Mono for the indexed/reference-number data throughout.
const archivo = Archivo({
  variable: "--font-archivo",
  subsets: ["latin"],
  weight: ["600", "700", "800"],
});

const sourceSans = Source_Sans_3({
  variable: "--font-source-sans",
  subsets: ["latin"],
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ResearchHub",
  description:
    "Ask questions over a corpus of academic papers with transparent, guardrail-verified retrieval-augmented answers.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${archivo.variable} ${sourceSans.variable} ${jetbrainsMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-bg text-ink">
        <Auth0ProviderWithConfig>
          <header className="border-b border-border bg-surface/85 backdrop-blur">
            <nav className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4 sm:px-6">
              <Link
                href="/"
                className="flex items-center gap-2 font-[family-name:var(--font-display)] text-lg font-extrabold tracking-tight text-ink"
              >
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-accent text-sm text-accent-ink">
                  R
                </span>
                ResearchHub
              </Link>
              <div className="flex items-center gap-6 text-sm font-medium text-ink-soft">
                <Link href="/" className="transition-colors hover:text-accent">
                  Ask
                </Link>
                <Link href="/papers" className="transition-colors hover:text-accent">
                  Papers
                </Link>
                {AUTH0_CONFIGURED && <AuthStatus />}
              </div>
            </nav>
          </header>
          <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-4 py-8 sm:px-6">
            {children}
          </main>
          <footer className="border-t border-border py-6 text-center text-xs text-ink-faint">
            ResearchHub — academic-paper RAG with hybrid retrieval and citation
            guardrails.
          </footer>
        </Auth0ProviderWithConfig>
      </body>
    </html>
  );
}
