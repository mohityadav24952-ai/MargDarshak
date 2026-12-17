"use client";
/** Real OSM properties (Static). Demo: simulated room offers in their own labelled block. Live: book on site. */
import { useState } from "react";
import { Radio, RadioGroup, Label } from "react-aria-components";
import { useHotels } from "@/lib/api/hooks/journeys";
import type { HotelChoice } from "@/lib/api/types";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { ErrorState } from "@/components/ui/ErrorState";
import { providerLinks } from "@/lib/stays";
import { LiveHotelOffers } from "./LiveHotelOffers";
import { rupees } from "@/lib/format";

type Room = { offer_ref: string; room_name: string; total_minor: number; price_per_night_minor: number; policy: string; rooms_left: number };
type Prop = { id: string; name: string; kind: string; address: string | null; stars: number | null; handoff_url: string; room_offers: Room[] };

function addDays(d: string, n: number) {
  const x = new Date(`${d}T00:00:00Z`);
  x.setUTCDate(x.getUTCDate() + n);
  return x.toISOString().slice(0, 10);
}

export function HotelSection({ cityId, arriveDate, onChange }: { cityId: string; arriveDate: string; onChange: (c: HotelChoice | null) => void }) {
  const [nights, setNights] = useState(1);
  const [value, setValue] = useState("none");
  const checkOut = addDays(arriveDate, nights);
  const q = useHotels(cityId, arriveDate, checkOut);
  const props = (q.data?.properties ?? []) as Prop[];
  const cityName = cityId.replace(/^city:/, "").split("-").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
  function pick(v: string) {
    setValue(v);
    if (v === "none") return onChange(null);
    const [hotelId, ref] = v.split("|");
    onChange({ hotel_id: hotelId!, room_offer_ref: ref || null, check_in: arriveDate, check_out: checkOut });
  }
  return (
    <section aria-labelledby="hotel-h" className="form-card">
      <h2 id="hotel-h" className="step-h">Add a stay (optional)</h2>
      <label className="flex items-center gap-2 text-sm">
        Nights
        <input type="number" min={1} max={30} value={nights} onChange={(e) => { setNights(Math.max(1, Number(e.target.value) || 1)); pick("none"); }}
          className="field-input w-20" />
      </label>
      <LiveHotelOffers cityId={cityId} cityName={cityName} checkIn={arriveDate} checkOut={checkOut} adults={1} />
      {q.isLoading && <p className="text-sm">Loading places to stay…</p>}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && props.length === 0 && (
        <div className="grid gap-2">
          <p className="text-sm">OpenStreetMap has no mapped properties for this city in our data. You can still search for a stay on a provider&apos;s site;
            after booking, add the stay from your journey page.</p>
          <div className="stay-providers" role="group" aria-label="Search stays on a provider's site">
            {providerLinks({ cityName, checkIn: arriveDate, nights, guests: 1, rooms: 1 }).filter((l) => l.prefilled).map((l) => (
              <a key={l.name} className="dest-chip" href={l.url} target="_blank" rel="noopener noreferrer">{l.name}<span className="sr-only"> (opens in a new tab)</span></a>
            ))}
          </div>
          <ProvenanceBadge tag={{ label: "HANDOFF", note: "external provider search; no prices here" }} />
        </div>
      )}
      {q.data?.note && <p className="text-sm text-ink-muted">{q.data.note}</p>}
      {props.length > 0 && (
        <RadioGroup value={value} onChange={pick} className="grid gap-2">
          <Label className="sr-only">Stay</Label>
          <Radio value="none" className="text-sm">No stay</Radio>
          {props.map((p) => (
            <div key={p.id} className="grid gap-1 border-t border-line pt-2">
              <p className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{p.name}</span>
                <span className="text-xs text-ink-muted">{p.kind.replace("_", " ")}{p.stars ? ` · ${p.stars}★` : ""}</span>
                <ProvenanceBadge tag={{ label: "STATIC", note: "© OpenStreetMap contributors" }} />
              </p>
              {p.address && <p className="text-xs text-ink-muted">{p.address}</p>}
              {p.room_offers.length > 0 ? (
                <div className="sim-hatch grid gap-1 rounded-[var(--radius-sm)] border border-sim p-2">
                  <ProvenanceBadge tag={{ label: "SIMULATED", note: "Demo room offers, not real" }} />
                  {p.room_offers.map((r) => (
                    <Radio key={r.offer_ref} value={`${p.id}|${r.offer_ref}`} className="text-sm">
                      {r.room_name} · {rupees(r.total_minor)} total ({rupees(r.price_per_night_minor)}/night) · {r.policy}
                    </Radio>
                  ))}
                </div>
              ) : (
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <Radio value={`${p.id}|`}>Add this property (book on its site)</Radio>
                  <a className="underline" href={p.handoff_url} target="_blank" rel="noopener noreferrer">Property site<span className="sr-only"> (opens in a new tab)</span></a>
                  <ProvenanceBadge tag={{ label: "UNAVAILABLE", note: "price on the property's site" }} />
                </div>
              )}
            </div>
          ))}
        </RadioGroup>
      )}
    </section>
  );
}
