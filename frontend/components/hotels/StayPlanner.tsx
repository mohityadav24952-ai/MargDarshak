"use client";
/** Stays along the journey (D-035): add, edit or remove a stay at the destination or any stop, for any number of
 * nights, guests and rooms. Each stay is a stay leg on the server, booked like any other leg in "Booking" (provider
 * handoff + your reference; a simulated room in Demo Mode). Mapped properties come from OpenStreetMap (STATIC: a
 * mapped hotel says nothing about rooms or prices). Transport legs are never changed. */
import { useState } from "react";
import { ArrowSquareOut, Bed, MapPin, PencilSimple, Plus, Trash } from "@phosphor-icons/react";
import type { JourneyOut } from "@/lib/api/types";
import { useAddStay, useHotels, useRemoveStay, useUpdateStay, type StayBody } from "@/lib/api/hooks/journeys";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { LiveHotelOffers } from "./LiveHotelOffers";
import { TravelQuote } from "@/components/content/TravelQuote";
import { ErrorState } from "@/components/ui/ErrorState";
import { photoForPlace } from "@/lib/destinations";
import { LEG_STATUS, SOURCE } from "@/lib/status";
import { addDays, providerLinks } from "@/lib/stays";

type Leg = JourneyOut["legs"][number];
const label = (id: string) => (id.startsWith("city:") ? id.slice(5).split("-").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ") : id);
const istDate = (iso: string | null | undefined) =>
  iso ? new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date(iso)) : new Date().toISOString().slice(0, 10);
const nice = (d: string) => new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${d}T00:00:00Z`));
const nightsOf = (a: string, b: string) => Math.max(1, Math.round((Date.parse(b) - Date.parse(a)) / 864e5));

type Stop = { cityId: string; arrive: string; final: boolean };
type Draft = { legId: string | null; cityId: string; checkIn: string; nights: number; guests: number; rooms: number; hotelId: string | null };

function stopsOf(j: JourneyOut): Stop[] {
  const legs = j.legs.filter((l) => l.is_active && l.kind === "transport" && l.to_city).sort((a, b) => a.seq - b.seq);
  const out: Stop[] = [];
  legs.forEach((l, i) => {
    const cityId = String(l.to_city);
    if (!out.some((s) => s.cityId === cityId)) out.push({ cityId, arrive: istDate(l.arrive_at), final: i === legs.length - 1 });
  });
  return out;
}

const body = (d: Draft): StayBody => ({ city_id: d.cityId, check_in: d.checkIn, check_out: addDays(d.checkIn, d.nights), guests: d.guests, rooms: d.rooms, hotel_id: d.hotelId });

function StayForm({ initial, busy, onSave, onCancel }: { initial: Draft; busy: boolean; onSave: (d: Draft) => void; onCancel: () => void }) {
  const [d, setD] = useState(initial);
  const set = (p: Partial<Draft>) => setD((x) => ({ ...x, ...p }));
  const clamp = (v: string, max: number) => Math.min(max, Math.max(1, Number(v) || 1));
  return (
    <form className="stay-form" onSubmit={(e) => { e.preventDefault(); onSave(d); }} aria-label={`Stay in ${label(d.cityId)}`}>
      <label>Check-in<input type="date" required value={d.checkIn} onChange={(e) => e.target.value && set({ checkIn: e.target.value })} className="field" /></label>
      <label>Nights<input type="number" min={1} max={30} required value={d.nights} onChange={(e) => set({ nights: clamp(e.target.value, 30) })} className="field" /></label>
      <label>Check-out<input type="date" required min={addDays(d.checkIn, 1)} value={addDays(d.checkIn, d.nights)}
        onChange={(e) => { if (e.target.value > d.checkIn) set({ nights: Math.min(30, nightsOf(d.checkIn, e.target.value)) }); }} className="field" /></label>
      <label>Guests<input type="number" min={1} max={20} required value={d.guests} onChange={(e) => set({ guests: clamp(e.target.value, 20) })} className="field" /></label>
      <label>Rooms<input type="number" min={1} max={10} required value={d.rooms} onChange={(e) => set({ rooms: clamp(e.target.value, 10) })} className="field" /></label>
      <div className="stay-form-actions">
        <button type="submit" className="btn btn-primary" disabled={busy} aria-disabled={busy}>{busy ? "Saving…" : "Save stay"}</button>
        <button type="button" className="btn btn-quiet" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

function Properties({ d, editable, onPick }: { d: Draft; editable: boolean; onPick: (hotelId: string | null) => void }) {
  const q = useHotels(d.cityId, d.checkIn, addDays(d.checkIn, d.nights));
  const props = ((q.data?.properties ?? []) as { id: string; name: string; kind: string; address: string | null; handoff_url: string }[]).slice(0, 6);
  const city = label(d.cityId);
  if (q.isLoading) return <p className="text-sm text-ink-muted" role="status">Looking for mapped places to stay…</p>;
  if (q.isError) return <p className="text-sm text-ink-muted">Mapped properties could not be loaded right now. The provider searches above still work.</p>;
  if (!props.length) return <p className="text-sm text-ink-muted">OpenStreetMap has no mapped properties for {city} in our data. Use a provider search above.</p>;
  return (
    <ul className="stay-props" aria-label={`Mapped properties in ${city}`}>
      {props.map((p) => (
        <li key={p.id} className="stay-prop">
          <span className="stay-prop-icon" aria-hidden><Bed size={20} weight="light" /></span>
          <span className="min-w-0 grid gap-0.5">
            <span className="font-medium">{p.name}</span>
            <span className="text-xs text-ink-muted">{p.kind.replace("_", " ")}{p.address ? ` · ${p.address}` : ""}</span>
            <span className="flex flex-wrap items-center gap-2">
              <ProvenanceBadge tag={{ label: "STATIC", note: "© OpenStreetMap contributors; no rooms or prices" }} />
              <ProvenanceBadge tag={{ label: "UNAVAILABLE", note: "price and rooms only on the property's site" }} />
            </span>
          </span>
          <span className="stay-prop-actions">
            {editable && (
              <button type="button" className="btn btn-quiet" aria-pressed={d.hotelId === p.id} onClick={() => onPick(d.hotelId === p.id ? null : p.id)}>
                {d.hotelId === p.id ? "Chosen" : "Choose"}
              </button>
            )}
            <a className="btn btn-quiet" href={p.handoff_url} target="_blank" rel="noopener noreferrer">Site<ArrowSquareOut aria-hidden size={14} /><span className="sr-only"> (opens in a new tab)</span></a>
          </span>
        </li>
      ))}
    </ul>
  );
}

function stayText(l: Leg) {
  const b = l.active_booking;
  if (l.status === "CONFIRMED" && b) {
    const src = b.confirmation_source === "USER_REPORTED" ? "you marked it booked; not verified by MargDarshak" : SOURCE[b.confirmation_source ?? ""] ?? "confirmed";
    return `Booked (${src})${b.supplier_ref ? `, reference ${b.supplier_ref}` : ""}`;
  }
  if (l.status === "NOT_STARTED") return "Not booked yet: book it in Booking above (on the provider's site).";
  return LEG_STATUS[l.status] ?? l.status;
}

function StayCard({ leg, j, onEdit }: { leg: Leg; j: JourneyOut; onEdit: (d: Draft) => void }) {
  const remove = useRemoveStay(j.id);
  const update = useUpdateStay(j.id);
  const cityId = String(leg.from_city ?? leg.to_city);
  const d: Draft = { legId: leg.id, cityId, checkIn: istDate(leg.depart_at), nights: nightsOf(istDate(leg.depart_at), istDate(leg.arrive_at)),
    guests: leg.party?.guests ?? j.passengers, rooms: leg.party?.rooms ?? 1, hotelId: (leg.property as { id?: string } | null)?.id ?? null };
  const editable = leg.status === "NOT_STARTED";
  const photo = photoForPlace(cityId);
  const err = remove.error ?? update.error;
  return (
    <article className="stay-card" data-status={leg.status}>
      <div className="stay-card-media" aria-hidden>
        {photo ? (
          // eslint-disable-next-line @next/next/no-img-element -- Commons thumbnail (D-033)
          <img src={photo.src} alt="" width={500} height={360} loading="lazy" onError={(e) => { e.currentTarget.hidden = true; }} />
        ) : <MapPin size={30} weight="light" />}
      </div>
      <div className="stay-card-body">
        <h4 className="stay-card-title">{d.nights} {d.nights === 1 ? "night" : "nights"} in {label(cityId)}</h4>
        <p className="text-sm text-ink-muted">{nice(d.checkIn)} to {nice(addDays(d.checkIn, d.nights))} · {d.guests} {d.guests === 1 ? "guest" : "guests"} · {d.rooms} {d.rooms === 1 ? "room" : "rooms"}
          {leg.service_name && leg.property ? ` · ${leg.service_name}` : ""}</p>
        <p className="stay-status" role="status">{stayText(leg)}</p>
        <div className="stay-providers" role="group" aria-label={`Search stays in ${label(cityId)} on a provider's site`}>
          {providerLinks({ cityName: label(cityId), checkIn: d.checkIn, nights: d.nights, guests: d.guests, rooms: d.rooms }).map((l) => (
            <a key={l.name} href={l.url} target="_blank" rel="noopener noreferrer" className="dest-chip">
              {l.name}{l.prefilled ? "" : " (search there)"}<ArrowSquareOut aria-hidden size={13} /><span className="sr-only"> (opens in a new tab)</span>
            </a>
          ))}
        </div>
        <p className="text-xs text-ink-muted"><ProvenanceBadge tag={{ label: "HANDOFF", note: "external provider search" }} /> MargDarshak doesn&apos;t book hotels: rooms are booked on these sites.
          Booking.com and Google Hotels open with this city and dates filled in.</p>
        <LiveHotelOffers cityId={cityId} cityName={label(cityId)} checkIn={d.checkIn} checkOut={addDays(d.checkIn, d.nights)} adults={d.guests} />
        <Properties d={d} editable={editable && !update.isPending} onPick={(hotelId) => update.mutate({ legId: leg.id, body: body({ ...d, hotelId }) })} />
        {err && <ErrorState error={err} />}
        {editable ? (
          <div className="stay-card-actions">
            <button type="button" className="btn btn-quiet" onClick={() => onEdit(d)}><PencilSimple aria-hidden size={16} />Edit dates</button>
            <button type="button" className="btn btn-quiet" disabled={remove.isPending} onClick={() => remove.mutate(leg.id)}><Trash aria-hidden size={16} />Remove stay</button>
          </div>
        ) : <p className="text-xs text-ink-muted">A stay with a booking can&apos;t be edited or removed here; cancel its booking first.</p>}
      </div>
    </article>
  );
}

export function StayPlanner({ j }: { j: JourneyOut }) {
  const add = useAddStay(j.id);
  const update = useUpdateStay(j.id);
  const [draft, setDraft] = useState<Draft | null>(null);
  const stops = stopsOf(j);
  if (!stops.length) return null;
  const stays = j.legs.filter((l) => l.is_active && l.kind === "stay");
  const finished = j.status === "CANCELLED" || j.status === "COMPLETED";
  const save = (d: Draft) => {
    const done = { onSuccess: () => setDraft(null) };
    if (d.legId) update.mutate({ legId: d.legId, body: body(d) }, done);
    else add.mutate(body(d), done);
  };
  const err = add.error ?? update.error;
  return (
    <section aria-labelledby="stays-h" className="stays">
      <div className="stays-head">
        <div>
          <p className="page-eyebrow">Stays</p>
          <h2 id="stays-h" className="step-h">Where you&apos;ll stay</h2>
          <p className="text-sm text-ink-muted">Add a stay at your destination or at any stop, for as many nights as you like. Each stay appears in Booking above,
            where you book it on the provider&apos;s site and add your reference. MargDarshak does not book hotels itself, and stays never change your transport.</p>
        </div>
        <TravelQuote context="destination_selected" className="stays-quote" />
      </div>
      {err && <ErrorState error={err} />}
      <ol className="stays-stops">
        {stops.map((s) => {
          const here = stays.filter((x) => String(x.from_city ?? x.to_city) === s.cityId);
          return (
            <li key={s.cityId} className="stays-stop">
              <span className="stays-node" aria-hidden><MapPin size={16} weight="fill" /></span>
              <div className="stays-stop-body">
                <p className="stays-stop-title">{label(s.cityId)} <span className="text-sm text-ink-muted">{s.final ? "destination" : "stop"}, arrive {nice(s.arrive)}</span></p>
                {here.map((st) => draft?.legId === st.id ? (
                  <StayForm key={st.id} initial={draft} busy={update.isPending} onCancel={() => setDraft(null)} onSave={save} />
                ) : (
                  <StayCard key={st.id} leg={st} j={j} onEdit={setDraft} />
                ))}
                {draft && !draft.legId && draft.cityId === s.cityId ? (
                  <StayForm initial={draft} busy={add.isPending} onCancel={() => setDraft(null)} onSave={save} />
                ) : !finished && (
                  <button type="button" className="btn btn-secondary stays-add"
                    onClick={() => setDraft({ legId: null, cityId: s.cityId, checkIn: s.arrive, nights: 1, guests: Math.max(1, j.passengers), rooms: 1, hotelId: null })}>
                    <Plus aria-hidden size={16} />{here.length ? "Add another stay here" : "Add a stay at this stop"}
                  </button>
                )}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
