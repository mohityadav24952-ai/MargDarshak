/** Work-in-progress notices (D-026): which one shows, and hiding. Run: pnpm test:unit. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { pickBusy, useBusyStore } from "../lib/busy.ts";

const reset = () => useBusyStore.setState({ entries: {}, hidden: {} });

test("booking outranks planning; same kind shows the oldest", () => {
  reset();
  const { put } = useBusyStore.getState();
  put("plan-b", { kind: "planning", title: "Planning", body: "b", since: 2000 });
  put("plan-a", { kind: "planning", title: "Planning", body: "a", since: 1000 });
  assert.equal(pickBusy(useBusyStore.getState().entries, {})?.id, "plan-a");
  put("booking-j", { kind: "booking", title: "Booking", body: "j" });
  assert.equal(pickBusy(useBusyStore.getState().entries, {})?.id, "booking-j");
});

test("an update keeps the first start and registration time", () => {
  reset();
  const { put } = useBusyStore.getState();
  put("x", { kind: "planning", title: "Planning", body: "x", detail: "1 of 4" });
  const first = useBusyStore.getState().entries.x!;
  put("x", { kind: "planning", title: "Planning", body: "x", detail: "2 of 4" });
  const next = useBusyStore.getState().entries.x!;
  assert.equal(next.detail, "2 of 4");
  assert.equal(next.since, first.since);
  assert.equal(next.addedAt, first.addedAt);
});

test("hiding skips to the next notice, and ending the work clears the hide", () => {
  reset();
  const { put, hide, drop } = useBusyStore.getState();
  put("booking-j", { kind: "booking", title: "Booking", body: "j" });
  put("plan-a", { kind: "planning", title: "Planning", body: "a" });
  hide("booking-j");
  let s = useBusyStore.getState();
  assert.equal(pickBusy(s.entries, s.hidden)?.id, "plan-a");
  drop("booking-j");
  s = useBusyStore.getState();
  assert.equal(s.hidden["booking-j"], undefined);
  put("booking-j", { kind: "booking", title: "Booking", body: "j" });
  s = useBusyStore.getState();
  assert.equal(pickBusy(s.entries, s.hidden)?.id, "booking-j");
});
