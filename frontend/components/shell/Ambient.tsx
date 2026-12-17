"use client";
/** Afterglow ambience (D-037), Cinematic only: one pointer listener for the whole page, throttled to one update per
 * animation frame. It moves a soft cursor orb (CSS vars on <html>) and, over an interactive card, sets --mx/--my on
 * that card so its border spotlight follows the pointer. Nothing runs on touch devices, with reduced motion or
 * the "still" setting, or in Minimalist. Purely decorative: pointer-events none, aria-hidden. */
import { useEffect } from "react";
import { useLook } from "@/lib/look";

const CARDS = ".route-card, .hotel-card, .dest-card, .journey-card, .stay-card, .summary-card, .booking-card, .why-step, .about-steps li";

export function Ambient() {
  const look = useLook();
  useEffect(() => {
    const root = document.documentElement;
    const fine = window.matchMedia("(hover: hover) and (pointer: fine)");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (look !== "cinematic" || !fine.matches || still.matches || root.dataset.motion === "still") {
      root.removeAttribute("data-orb");
      return;
    }
    let x = 0, y = 0, target: Element | null = null, frame = 0;
    let lastMag: HTMLElement | null = null;
    const paint = () => {
      frame = 0;
      root.style.setProperty("--orb-x", `${x}px`);
      root.style.setProperty("--orb-y", `${y}px`);
      // D-039 magnetic CTAs: at most 3 px toward the pointer, mouse only (this handler ignores touch and pen).
      const mag = target?.closest(".magnetic") as HTMLElement | null;
      if (mag !== lastMag) { lastMag?.style.removeProperty("--mag-x"); lastMag?.style.removeProperty("--mag-y"); lastMag = mag; }
      if (mag) {
        const r = mag.getBoundingClientRect();
        const dx = (x - (r.left + r.width / 2)) / (r.width / 2), dy = (y - (r.top + r.height / 2)) / (r.height / 2);
        mag.style.setProperty("--mag-x", `${Math.max(-1, Math.min(1, dx)) * 3}px`);
        mag.style.setProperty("--mag-y", `${Math.max(-1, Math.min(1, dy)) * 2}px`);
      }
      const card = target?.closest(CARDS) as HTMLElement | null;
      if (card) {
        const r = card.getBoundingClientRect();
        card.style.setProperty("--mx", `${x - r.left}px`);
        card.style.setProperty("--my", `${y - r.top}px`);
      }
    };
    const move = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") return;
      x = e.clientX; y = e.clientY; target = e.target as Element;
      root.dataset.orb = "on";
      if (!frame) frame = requestAnimationFrame(paint);
    };
    const leave = () => root.removeAttribute("data-orb");
    window.addEventListener("pointermove", move, { passive: true });
    document.addEventListener("pointerleave", leave);
    return () => {
      window.removeEventListener("pointermove", move);
      document.removeEventListener("pointerleave", leave);
      if (frame) cancelAnimationFrame(frame);
      root.removeAttribute("data-orb");
    };
  }, [look]);
  return <div className="ambient" aria-hidden><span className="ambient-aurora" /><span className="ambient-orb" /><span className="ambient-grain" /></div>;
}
