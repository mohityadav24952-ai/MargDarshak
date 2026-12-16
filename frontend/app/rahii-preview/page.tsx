/** Rahii preview lab (D-024): development only. Production builds answer 404 unless NEXT_PUBLIC_RAHII_LAB=1 is set
 * at build time; never indexed. The lab drives its own isolated Rahii store with a fake clock. */
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { RahiiLab } from "@/components/rahii/lab/RahiiLab";

// Checked per request: a prerendered page would answer 200 even when notFound() ran at build time.
export const dynamic = "force-dynamic";

export const metadata: Metadata = { title: "Rahii lab (development)", robots: { index: false, follow: false } };

export default function RahiiPreviewPage() {
  if (process.env.NODE_ENV === "production" && process.env.NEXT_PUBLIC_RAHII_LAB !== "1") notFound();
  return <RahiiLab />;
}
