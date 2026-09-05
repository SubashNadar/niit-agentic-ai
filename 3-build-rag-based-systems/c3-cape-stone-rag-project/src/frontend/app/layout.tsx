import type { Metadata } from "next";
import { JetBrains_Mono, Playfair_Display, Source_Sans_3 } from "next/font/google";
import { AppHeader } from "@/components/AppHeader";
import { Auth0ProviderWithConfig } from "@/lib/auth0-provider";
import "./globals.css";

// "Broadsheet" theme (see globals.css) — Playfair Display for oversized editorial
// display type, Source Sans 3 for body/UI, JetBrains Mono for the indexed/
// reference-number data (citation IDs, scores) that reads like footnote numerals.
const playfair = Playfair_Display({
  variable: "--font-playfair",
  subsets: ["latin"],
  weight: ["700", "800", "900"],
  style: ["normal", "italic"],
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
      className={`${playfair.variable} ${sourceSans.variable} ${jetbrainsMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-bg text-ink">
        <Auth0ProviderWithConfig>
          <AppHeader />
          <main className="flex w-full flex-1 flex-col px-4 py-8 sm:px-6 lg:px-10">
            {children}
          </main>
          <footer className="border-t-2 border-ink py-6 text-center font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-widest text-ink-faint">
            ResearchHub — academic-paper RAG with hybrid retrieval and citation
            guardrails.
          </footer>
        </Auth0ProviderWithConfig>
      </body>
    </html>
  );
}
