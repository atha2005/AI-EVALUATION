import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";

import Providers, { ClerkTokenBridge } from "./providers";
import "../styles/globals.css";
import { DEMO_MODE } from "@/lib/demo-mode";

export const metadata: Metadata = {
  title: "AI Evaluation Platform",
  description: "Production-grade AI model evaluation platform with trust scoring, regression detection, and compliance reporting.",
};

type RootLayoutProps = {
  children: React.ReactNode;
};

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en">
      <body>
        {DEMO_MODE ? (
          <Providers>
            {children}
          </Providers>
        ) : (
          <ClerkProvider>
            <Providers>
              <ClerkTokenBridge />
              {children}
            </Providers>
          </ClerkProvider>
        )}
      </body>
    </html>
  );
}
