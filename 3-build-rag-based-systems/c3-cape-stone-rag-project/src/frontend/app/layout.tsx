import type { Metadata } from "next";
import { Archivo, JetBrains_Mono, Source_Sans_3 } from "next/font/google";
import { AppHeader } from "@/components/AppHeader";
import { Auth0ProviderWithConfig } from "@/lib/auth0-provider";
import "./globals.css";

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
          <AppHeader />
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
