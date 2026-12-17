/** Explore India: the full 20-destination catalogue (D-033). Discovery only; a card opens the planner with that
 * destination set, and the planner says so when it uses the nearest covered city instead. */
import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "@phosphor-icons/react/dist/ssr";
import { DestinationCatalogue } from "@/components/home/DestinationCatalogue";

export const metadata: Metadata = { title: "Explore India · MargDarshak" };

export default function DestinationsPage() {
  return (
    <div className="dest-page">
      <Link href="/" className="dest-back"><ArrowLeft aria-hidden size={16} /> Back to the planner</Link>
      <h1 className="section-title">Explore India</h1>
      <p className="section-sub">From the Himalayas to the Backwaters, discover incredible destinations. Pick one to start planning;
        prices and availability appear only after a search.</p>
      <DestinationCatalogue />
    </div>
  );
}
