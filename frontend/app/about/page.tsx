export default function About() {
  return (
    <article className="prose max-w-2xl">
      <h1 className="text-2xl font-semibold">How MargDarshak works</h1>
      <section id="data-sources" className="mt-4">
        <h2 className="text-lg font-semibold">Data sources and labels</h2>
        <ul className="list-disc pl-5">
          <li>Railway stations and timetables: Datameet Indian Railways dataset (CC0), snapshot from 2016; trains show a “Timetable snapshot (2016)” label. Verify on IRCTC.</li>
          <li>Airports: OurAirports (public domain).</li>
          <li>Hotels: © OpenStreetMap contributors (ODbL).</li>
          <li>Simulated buses, hotel rooms and bookings exist only in Demo Mode and are always labelled “Simulation”.</li>
        </ul>
      </section>
    </article>
  );
}
