import type { Metadata } from "next";
import { IBM_Plex_Sans, JetBrains_Mono, Sora } from "next/font/google";
import { AppShell } from "@/components/AppShell";
import { Auth0ProviderWithConfig } from "@/lib/auth0-provider";
import "./globals.css";

// "Graphite" theme (see globals.css) — Sora for display type, IBM Plex Sans for
// body/UI, JetBrains Mono for the indexed/reference-number data (citation IDs, scores,
// dock tables).
const sora = Sora({
  variable: "--font-sora",
  subsets: ["latin"],
  weight: ["500", "600", "700"],
});

const ibmPlexSans = IBM_Plex_Sans({
  variable: "--font-ibm-plex-sans",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains-mono",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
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
      className={`${sora.variable} ${ibmPlexSans.variable} ${jetbrainsMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-bg text-ink">
        <Auth0ProviderWithConfig>
          <AppShell>{children}</AppShell>
        </Auth0ProviderWithConfig>
      </body>
    </html>
  );
}
