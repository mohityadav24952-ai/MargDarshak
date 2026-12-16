import type { Metadata } from "next";
import "./globals.css";
import "./rahii.css";
import { fraunces, plexMono, plexSans } from "./fonts";
import { Providers } from "./providers";
import { AppShell } from "@/components/shell/AppShell";
import { API_BASE_URL } from "@/lib/constants";

export const metadata: Metadata = {
  title: "MargDarshak",
  description: "Multimodal travel planner for India: bus, train, flight and hotel, with honest data labels.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${fraunces.variable} ${plexSans.variable} ${plexMono.variable}`}>
      <head>
        {/* Perf (D-025): open the connection to the API while the page is still loading. */}
        <link rel="preconnect" href={new URL(API_BASE_URL).origin} crossOrigin="anonymous" />
      </head>
      <body>
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
