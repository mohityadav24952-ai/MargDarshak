/** Display formatting in IST (all Indian domestic travel). */
import type { Money } from "./api/types";

const IST = "Asia/Kolkata";
const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

export function rupees(minor: number): string {
  return inr.format(Math.round(minor / 100));
}

export function money(m: Money | null | undefined): string {
  if (!m) return "Price not available";
  return m.min_minor === m.max_minor ? rupees(m.min_minor) : `${rupees(m.min_minor)}–${rupees(m.max_minor)}`;
}

export function duration(min: number): string {
  const h = Math.floor(min / 60);
  const m = min % 60;
  return h ? `${h} h${m ? ` ${m} min` : ""}` : `${m} min`;
}

export function time(iso: string | null | undefined): string {
  if (!iso) return "Flexible";
  return new Intl.DateTimeFormat("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: IST }).format(
    new Date(iso),
  );
}

export function dayDate(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: IST }).format(
    new Date(iso),
  );
}

export function placeName(id: string): string {
  const raw = id.includes(":") ? id.split(":").slice(1).join(":") : id;
  return raw.replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export const MODE_LABEL: Record<string, string> = { FLIGHT: "Flight", TRAIN: "Train", BUS: "Bus", HOTEL: "Hotel", CAB: "Cab" };
