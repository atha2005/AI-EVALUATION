import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";

import Providers from "./providers";
import "../styles/globals.css";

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
        <ClerkProvider>
          <Providers>
            {children}
          </Providers>
        </ClerkProvider>
      </body>
    </html>
  );
}
