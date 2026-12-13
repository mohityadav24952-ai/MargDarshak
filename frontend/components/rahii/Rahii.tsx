"use client";
/** Rahii, the living milestone (DESIGN.md §9). One instance per screen, driven by useRahiiState.
 * SVG groups: shadow, legs, body, satchel, cap, plate, eyes, brows, mouth. Motion transforms/opacity only;
 * static under prefers-reduced-motion; paused when the tab is hidden. Decorative: the state is announced
 * by the surrounding aria-live text, so the SVG itself is aria-hidden unless `announce` is set. */
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import { POSES, type RahiiState } from "./poses";

const CAP = { saffron: "var(--saffron)", teal: "var(--marg-teal)", warning: "var(--warning)", muted: "var(--ink-muted)" };

function usePageVisible() {
  const [v, setV] = useState(true);
  useEffect(() => {
    const on = () => setV(document.visibilityState === "visible");
    document.addEventListener("visibilitychange", on);
    return () => document.removeEventListener("visibilitychange", on);
  }, []);
  return v;
}

function useBlink(enabled: boolean) {
  const [closed, setClosed] = useState(false);
  useEffect(() => {
    if (!enabled) return;
    let t: ReturnType<typeof setTimeout>;
    const loop = () => {
      t = setTimeout(() => {
        setClosed(true);
        setTimeout(() => setClosed(false), 140);
        loop();
      }, 4000 + Math.random() * 2000);
    };
    loop();
    return () => clearTimeout(t);
  }, [enabled]);
  return closed;
}

export function Rahii({
  state = "idle",
  size = 72,
  plate,
  announce = false,
  className,
}: {
  state?: RahiiState;
  size?: 40 | 72 | 120;
  plate?: { code: string; km?: number | null };
  announce?: boolean;
  className?: string;
}) {
  const pose = POSES[state];
  const reduce = useReducedMotion() ?? false;
  const visible = usePageVisible();
  const animate = !reduce && visible;
  const blink = useBlink(animate && (pose.eyes === "open" || pose.eyes === "wide"));
  const eyes = blink ? "closed" : pose.eyes;
  const code = (plate?.code ?? "MRG").slice(0, 3).toUpperCase();
  const km = plate?.km != null ? String(Math.round(plate.km)) : "0";

  const bodyAnim = !animate
    ? undefined
    : pose.base === "idle"
      ? { y: [0, -2, 0], transition: { duration: 3, repeat: Infinity, ease: "easeInOut" as const } }
      : pose.base === "celebrating"
        ? { y: [0, -10, 0], scaleY: [1, 1.04, 0.96, 1], transition: { duration: 0.6, ease: "easeOut" as const } }
        : pose.base === "concerned"
          ? { rotate: -3, transition: { duration: 0.32 } }
          : { y: 0, rotate: 0 };

  const pupil = eyes === "up" ? { dx: -2, dy: -3 } : { dx: 0, dy: 0 };
  return (
    <svg
      viewBox="0 0 120 140"
      width={size}
      height={(size * 140) / 120}
      className={className}
      role={announce ? "img" : undefined}
      aria-label={announce ? pose.label : undefined}
      aria-hidden={announce ? undefined : true}
      focusable="false"
      data-rahii-state={state}
    >
      <g id="shadow">
        <ellipse cx="60" cy="132" rx="30" ry="5" fill="var(--ink)" opacity="0.12" />
      </g>
      <motion.g animate={bodyAnim} style={{ originX: "60px", originY: "130px" }}>
        <g id="legs" fill="var(--ink)">
          <rect x="44" y="114" width="9" height="16" rx="4" />
          <rect x="67" y="114" width="9" height="16" rx="4" />
        </g>
        <g id="body">
          <path d="M24 118 V54 a36 36 0 0 1 72 0 V118 a4 4 0 0 1 -4 4 H28 a4 4 0 0 1 -4 -4 Z" fill="var(--surface)" stroke="var(--ink)" strokeWidth="3" />
        </g>
        <g id="satchel">
          <path d="M30 70 L86 112" stroke="var(--ink-muted)" strokeWidth="3" strokeLinecap="round" />
          <rect x="78" y="104" width="16" height="12" rx="3" fill="var(--surface-2)" stroke="var(--ink-muted)" strokeWidth="2" />
        </g>
        <motion.g
          id="cap"
          animate={animate && pose.base === "celebrating" ? { y: [0, -6, 0], transition: { duration: 0.5, delay: 0.1 } } : { y: 0 }}
        >
          <path d="M27 50 a33 33 0 0 1 66 0 Z" fill={CAP[pose.cap]} stroke="var(--ink)" strokeWidth="3" />
        </motion.g>
        <g id="plate">
          <rect x="34" y="84" width="52" height="24" rx="4" fill="var(--surface-2)" stroke="var(--line)" strokeWidth="1.5" />
          <text x="60" y="95" textAnchor="middle" fontSize="9" fontFamily="var(--font-mono)" fontWeight="600" fill="var(--ink)">{code}</text>
          <text x="60" y="105" textAnchor="middle" fontSize="8" fontFamily="var(--font-mono)" fill="var(--ink-muted)">{km}</text>
        </g>
        <g id="eyes">
          {[46, 74].map((cx) =>
            eyes === "closed" ? (
              <path key={cx} d={`M${cx - 6} 66 h12`} stroke="var(--ink)" strokeWidth="3" strokeLinecap="round" />
            ) : eyes === "happy" ? (
              <path key={cx} d={`M${cx - 6} 68 q6 -8 12 0`} fill="none" stroke="var(--ink)" strokeWidth="3" strokeLinecap="round" />
            ) : (
              <g key={cx}>
                <circle cx={cx} cy="66" r={eyes === "wide" ? 9 : 8} fill="var(--surface)" stroke="var(--ink)" strokeWidth="2.5" />
                <motion.circle
                  cx={cx + pupil.dx}
                  cy={66 + pupil.dy}
                  r="3.5"
                  fill="var(--ink)"
                  animate={animate && pose.base === "thinking" ? { cx: [cx - 2, cx + 1, cx - 2], transition: { duration: 2.4, repeat: Infinity } } : undefined}
                />
              </g>
            ),
          )}
        </g>
        <g id="brows" stroke="var(--ink)" strokeWidth="2.5" strokeLinecap="round">
          {pose.brows === "raised" && (<><path d="M39 53 q7 -5 14 0" fill="none" /><path d="M67 55 h14" /></>)}
          {pose.brows === "worried" && (<><path d="M39 55 L53 52" /><path d="M67 52 L81 55" /></>)}
          {pose.brows === "flat" && (<><path d="M40 55 h12" /><path d="M68 55 h12" /></>)}
          {pose.brows === "neutral" && (<><path d="M40 54 q6 -3 12 0" fill="none" /><path d="M68 54 q6 -3 12 0" fill="none" /></>)}
        </g>
        <g id="mouth" stroke="var(--ink)" strokeWidth="2.5" strokeLinecap="round" fill="none">
          {pose.mouth === "smile" && <path d="M52 78 q8 6 16 0" />}
          {pose.mouth === "small" && <path d="M56 79 h8" />}
          {pose.mouth === "open" && <path d="M51 76 q9 10 18 0 Z" fill="var(--ink)" />}
          {pose.mouth === "flat" && <path d="M52 79 h16" />}
          {pose.mouth === "wavy" && <path d="M52 79 q4 -3 8 0 q4 3 8 0" />}
        </g>
        {pose.base === "concerned" && (
          <motion.path
            d="M92 44 q3 5 0 8 q-3 -3 0 -8 Z"
            fill="var(--info)"
            initial={{ y: 0, opacity: 1 }}
            animate={animate ? { y: 8, opacity: 0, transition: { duration: 1.2, delay: 0.3 } } : undefined}
          />
        )}
        {pose.base === "thinking" && (
          <motion.path
            d="M40 14 q20 -12 40 0"
            fill="none"
            stroke="var(--ink-muted)"
            strokeWidth="2"
            strokeDasharray="3 4"
            initial={{ pathLength: animate ? 0 : 1 }}
            animate={{ pathLength: 1, transition: { duration: 1.2, repeat: animate ? Infinity : 0, repeatDelay: 0.6 } }}
          />
        )}
      </motion.g>
    </svg>
  );
}
