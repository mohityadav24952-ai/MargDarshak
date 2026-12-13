import type { Metadata } from "next";
import "./globals.css";
import { fraunces, plexMono, plexSans } from "./fonts";
import { Providers } from "./providers";
import { AppShell } from "@/components/shell/AppShell";

export const metadata: Metadata = {
  title: "MargDarshak",
  description: "Multimodal travel planner for India: bus, train, flight and hotel, with honest data labels.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${fraunces.variable} ${plexSans.variable} ${plexMono.variable}`}>
      <body>
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
