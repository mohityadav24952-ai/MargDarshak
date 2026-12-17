/** Why MargDarshak: one journey across modes, said truthfully (sources are labelled; some bookings finish on the
 * supplier's own site). The photo is a free-licence Commons file, credited on the banner. */
import { AirplaneTilt, Bed, Bus, Train } from "@phosphor-icons/react/dist/ssr";
import { FORT_PHOTO } from "@/lib/destinations";

const STEPS = [
  { icon: Train, label: "Train", note: "Timetables to plan, booking on IRCTC" },
  { icon: AirplaneTilt, label: "Flight", note: "Fares labelled with their source" },
  { icon: Bus, label: "Bus", note: "Linked to the operator's own page" },
  { icon: Bed, label: "Hotels", note: "Near where you arrive" },
];

export function WhyMargDarshak() {
  return (
    <section className="why" aria-labelledby="why-h">
      {/* eslint-disable-next-line @next/next/no-img-element -- Commons serves pre-sized thumbnails; no optimizer (D-033) */}
      <img src={FORT_PHOTO.src} srcSet={FORT_PHOTO.srcSet} sizes="(min-width: 1024px) 760px, 100vw" alt="" width={960} height={641}
        loading="lazy" decoding="async" className="why-img" />
      <div className="why-body">
        <h2 id="why-h" className="why-title">Why MargDarshak?</h2>
        <p className="why-sub">A smarter way to plan, book and track your journey across India.</p>
        <ol className="why-path" aria-label="One journey, several ways to travel">
          {STEPS.map(({ icon: Icon, label, note }) => (
            <li key={label} className="why-step">
              <span className="why-node"><Icon aria-hidden size={24} weight="light" /></span>
              <strong>{label}</strong>
              <span className="why-note">{note}</span>
            </li>
          ))}
        </ol>
        <p className="why-foot">Every price and time shows where it came from. Some bookings are finished on the supplier&apos;s own site.</p>
      </div>
      <a className="why-credit" href={FORT_PHOTO.credit.source} target="_blank" rel="noopener noreferrer">
        {FORT_PHOTO.caption}. Photo: {FORT_PHOTO.credit.author}, {FORT_PHOTO.credit.license}
      </a>
    </section>
  );
}
