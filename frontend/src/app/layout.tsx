import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";

import Providers from "./providers";
import "../styles/globals.css";

export const metadata: Metadata = {
  title: "Phase 3 Dashboard",
  description: "Next.js dashboard scaffold for the Phase 3 evaluation platform.",
};

type RootLayoutProps = {
  children: React.ReactNode;
};

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en">
      <body>
        <ClerkProvider>
          <Providers>
            <div className="min-h-screen bg-[radial-gradient(circle_at_top,_#1f2937,_#020617_55%)] text-slate-100">
              <div className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-6 py-10">
                <header className="mb-10 flex items-center justify-between border-b border-white/10 pb-6">
                  <div>
                    <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
                      Phase 3
                    </p>
                    <h1 className="mt-2 text-3xl font-semibold tracking-tight">
                      Evaluation Dashboard
                    </h1>
                  </div>
                  <div className="rounded-full border border-cyan-400/40 bg-cyan-400/10 px-4 py-2 text-sm text-cyan-200">
                    Shared app providers
                  </div>
                </header>
                <main className="flex-1">{children}</main>
              </div>
            </div>
          </Providers>
        </ClerkProvider>
      </body>
    </html>
  );
}
