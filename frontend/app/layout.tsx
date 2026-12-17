import type { Metadata } from "next";
import "./globals.css";
import "./rahii.css";
import "./looks.css";
import { fraunces, plexMono, plexSans } from "./fonts";
import { Providers } from "./providers";
import { AppShell } from "@/components/shell/AppShell";
import { API_BASE_URL } from "@/lib/constants";
import { LOOK_BOOT } from "@/lib/look-boot";

export const metadata: Metadata = {
  title: "MargDarshak",
  description: "Multimodal travel planner for India: bus, train, flight and hotel, with honest data labels.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${fraunces.variable} ${plexSans.variable} ${plexMono.variable}`}>
      <head>
        {/* Visual mode before first paint (D-035): no flash when Minimalist is saved. */}
        <script dangerouslySetInnerHTML={{ __html: LOOK_BOOT }} />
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
