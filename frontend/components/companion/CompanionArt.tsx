"use client";
/** The three travel companions drawn on one shared rig (viewBox 120×140): Rahii (bird), Panda, Meowchu (cat).
 * Same eyes/brows/mouth/arms for all, so every app state reads the same across characters (DESIGN.md §9,
 * D-016). Motion transforms/opacity only; static under prefers-reduced-motion; paused when the tab is hidden. */
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import type { CompanionId } from "@/lib/store";
import { POSES, type RahiiState } from "@/components/rahii/poses";
import { RahiiFigure } from "./RahiiFigure";

/* Illustration palette (art colours, not UI tokens): forest teal, saffron, cream, ink. */
const C = {
  ink: "#1d2a29",
  teal: "#0e6b63",
  tealDeep: "#0a4f49",
  saffron: "#e8912d",
  saffronDeep: "#c9701a",
  cream: "#fbf1de",
  white: "#ffffff",
  orange: "#ef9a3c",
  orangeDeep: "#d97a1f",
  khaki: "#b98a4a",
  khakiDeep: "#8f6631",
  pack: "#2f5d50",
  blush: "#f2a28a",
  // Rahii (D-023, prompts/UI2 character sheet): blue explorer bird, saffron scarf, tan hat, leather pack.
  blue: "#4a78c2",
  blueDeep: "#2d528f",
  blueTip: "#9cc0ee",
  scarf: "#e8692d",
  scarfDeep: "#b9481a",
  hat: "#b98a4a",
  hatDeep: "#7d5a2c",
  badge: "#e9c46a",
  leather: "#8a5a2b",
  leatherDeep: "#5e3b19",
  mat: "#c8a06a",
  beak: "#f2a23a",
};

export function usePageVisible() {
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
    let u: ReturnType<typeof setTimeout>;
    const loop = () => {
      t = setTimeout(() => {
        setClosed(true);
        u = setTimeout(() => setClosed(false), 140);
        loop();
      }, 3500 + Math.random() * 2500);
    };
    loop();
    return () => { clearTimeout(t); clearTimeout(u); };
  }, [enabled]);
  return closed;
}

type Props = { kind: CompanionId; state: RahiiState; wave?: boolean; animate: boolean };

/** States in which Rahii points the way with a raised wing (guiding / welcoming / results ready). */
const GUIDING = new Set<RahiiState>(["idle", "listening", "explaining", "found"]);

export function CompanionArt({ kind, state, wave = false, animate }: Props) {
  const pose = POSES[state];
  const reduce = useReducedMotion() ?? false;
  const visible = usePageVisible();
  const live = animate && !reduce && visible;
  const blink = useBlink(live && (pose.eyes === "open" || pose.eyes === "wide"));
  const eyes = blink ? "closed" : pose.eyes;
  const sleeping = state === "resting" || state === "waking";
  const celebrating = pose.base === "celebrating";
  const thinking = pose.base === "thinking";
  const cool = state === "found";

  const bob = !live
    ? undefined
    : celebrating
      ? { y: [0, -14, 0, -8, 0], transition: { duration: 1.1, ease: "easeOut" as const } }
      : pose.base === "concerned"
        ? { rotate: -4, y: 0, transition: { duration: 0.32 } }
        : sleeping
          ? { scaleY: [1, 1.025, 1], transition: { duration: 3.2, repeat: Infinity, ease: "easeInOut" as const } }
          : { y: [0, -2.5, 0], rotate: 0, transition: { duration: 3, repeat: Infinity, ease: "easeInOut" as const } };

  // Arms/wings: right one waves on greeting; both up when celebrating; flap for Rahii when celebrating.
  const rightArm = !live
    ? undefined
    : celebrating
      ? { rotate: [-20, -150, -130, -150], transition: { duration: 0.9 } }
      : wave
        ? { rotate: [0, -120, -95, -120, -95, -120, 0], transition: { duration: 1.8, ease: "easeInOut" as const } }
        : { rotate: 0 };
  const leftArm = !live ? undefined : celebrating ? { rotate: [20, 150, 130, 150], transition: { duration: 0.9 } } : { rotate: 0 };

  if (kind === "rahii")
    return (
      <>
        <ellipse cx="60" cy="132" rx="30" ry="5" fill="#02060f" opacity="0.4" />
        <motion.g animate={bob} style={{ originX: "60px", originY: "132px" }}>
          <RahiiFigure eyes={eyes} brows={pose.brows} mouth={pose.mouth} thinking={thinking && live} cool={cool}
            guiding={!celebrating && !wave && GUIDING.has(state)} leftWing={leftArm} rightWing={rightArm} />
        </motion.g>
        {thinking && <ThinkingDots live={live} />}
        {sleeping && <Zzz live={live} />}
        {celebrating && live && <Confetti />}
      </>
    );

  return (
    <>
      <ellipse cx="60" cy="133" rx="30" ry="5" fill={C.ink} opacity="0.14" />
      {kind === "meowchu" && <Tail live={live} />}
      <motion.g animate={bob} style={{ originX: "60px", originY: "132px" }}>
        <Feet kind={kind} />
        <Backpack kind={kind} />
        <Body kind={kind} />
        <motion.g style={{ originX: "34px", originY: "84px" }} animate={leftArm}>
          <Arm kind={kind} side="left" />
        </motion.g>
        <motion.g style={{ originX: "86px", originY: "84px" }} animate={rightArm}>
          <Arm kind={kind} side="right" />
        </motion.g>
        <Neckwear kind={kind} />
        {kind === "panda" && <Camera />}
        <Head kind={kind} />
        <Face eyes={eyes} brows={pose.brows} mouth={pose.mouth} kind={kind} thinking={thinking && live} cool={cool} />
        <Headwear kind={kind} />
      </motion.g>
      {thinking && <ThinkingDots live={live} />}
      {sleeping && <Zzz live={live} />}
      {pose.base === "concerned" && (
        <motion.path d="M96 40 q3 5 0 8 q-3 -3 0 -8 Z" fill="#2f6fa3" initial={{ y: 0, opacity: 1 }}
          animate={live ? { y: 8, opacity: 0, transition: { duration: 1.2, delay: 0.3, repeat: Infinity, repeatDelay: 1.5 } } : undefined} />
      )}
      {celebrating && live && <Confetti />}
    </>
  );
}

function Body({ kind }: { kind: CompanionId }) {
  if (kind === "rahii")
    return (
      <g>
        <ellipse cx="60" cy="94" rx="30" ry="32" fill={C.blue} stroke={C.ink} strokeWidth="2.5" />
        <ellipse cx="60" cy="101" rx="21" ry="24" fill={C.cream} />
        <path d="M48 112 q4 3 8 0 M60 116 q4 3 8 0 M52 102 q4 3 8 0" stroke="#e7d6b8" strokeWidth="1.6" fill="none" strokeLinecap="round" />
      </g>
    );
  if (kind === "panda")
    return (
      <g>
        <ellipse cx="60" cy="98" rx="31" ry="29" fill={C.white} stroke={C.ink} strokeWidth="2.5" />
        <path d="M31 104 q29 30 58 0 v8 q-29 26 -58 0 Z" fill={C.ink} opacity="0.9" />
        <rect x="36" y="80" width="48" height="26" rx="12" fill={C.saffron} stroke={C.ink} strokeWidth="2" />
      </g>
    );
  return (
    <g>
      <ellipse cx="60" cy="98" rx="27" ry="29" fill={C.orange} stroke={C.ink} strokeWidth="2.5" />
      <ellipse cx="60" cy="104" rx="16" ry="20" fill={C.cream} />
      <path d="M36 92 q5 2 8 -2 M35 102 q5 2 8 -2 M84 92 q-5 2 -8 -2 M85 102 q-5 2 -8 -2" stroke={C.orangeDeep} strokeWidth="2.5" strokeLinecap="round" fill="none" />
    </g>
  );
}

function Feet({ kind }: { kind: CompanionId }) {
  const fill = kind === "rahii" ? C.beak : kind === "panda" ? C.ink : C.cream;
  return (
    <g fill={fill} stroke={C.ink} strokeWidth="2">
      {kind === "rahii" ? (
        <>
          <path d="M46 123 l-7 7 M46 123 l0 8 M46 123 l7 7" stroke={C.beak} strokeWidth="3.6" strokeLinecap="round" />
          <path d="M74 123 l-7 7 M74 123 l0 8 M74 123 l7 7" stroke={C.beak} strokeWidth="3.6" strokeLinecap="round" />
        </>
      ) : (
        <>
          <ellipse cx="46" cy="127" rx="10" ry="6" />
          <ellipse cx="74" cy="127" rx="10" ry="6" />
        </>
      )}
    </g>
  );
}

function Backpack({ kind }: { kind: CompanionId }) {
  if (kind === "rahii")
    return (
      <g>
        <rect x="76" y="72" width="24" height="38" rx="8" fill={C.leather} stroke={C.ink} strokeWidth="2" />
        <rect x="79" y="92" width="18" height="12" rx="3" fill={C.leatherDeep} stroke={C.ink} strokeWidth="1.5" />
        <rect x="74" y="62" width="28" height="12" rx="6" fill={C.mat} stroke={C.ink} strokeWidth="1.8" />
        <path d="M80 62 v12 M96 62 v12" stroke={C.leatherDeep} strokeWidth="1.6" />
      </g>
    );
  const fill = C.pack;
  return (
    <g>
      <rect x="78" y="74" width="20" height="34" rx="7" fill={fill} stroke={C.ink} strokeWidth="2" />
      <rect x="81" y="92" width="14" height="10" rx="3" fill={C.tealDeep} stroke={C.ink} strokeWidth="1.5" />
      {kind === "panda" && <rect x="80" y="66" width="18" height="10" rx="5" fill={C.khaki} stroke={C.ink} strokeWidth="1.5" />}
    </g>
  );
}

function Arm({ kind, side }: { kind: CompanionId; side: "left" | "right" }) {
  const x = side === "left" ? 34 : 86;
  const dir = side === "left" ? -1 : 1;
  if (kind === "rahii")
    return (
      <g>
        <path d={`M${x} 82 q${dir * 16} 10 ${dir * 10} 30 q${dir * -8} -4 ${dir * -12} -14 Z`} fill={C.blueDeep} stroke={C.ink} strokeWidth="2.2"
          strokeLinejoin="round" />
        <path d={`M${x + dir * 8} 104 q${dir * 4} 4 ${dir * 2} 8 M${x + dir * 4} 101 q${dir * 4} 4 ${dir * 2} 8`} stroke={C.blueTip} strokeWidth="1.8"
          fill="none" strokeLinecap="round" />
      </g>
    );
  const fill = kind === "panda" ? C.ink : C.orange;
  return <path d={`M${x} 84 q${dir * 10} 6 ${dir * 8} 22`} stroke={fill} strokeWidth="10" strokeLinecap="round" fill="none" />;
}

function Neckwear({ kind }: { kind: CompanionId }) {
  if (kind === "rahii")
    return (
      <g>
        <path d="M38 72 q22 12 44 0 v7 q-22 12 -44 0 Z" fill={C.scarf} stroke={C.ink} strokeWidth="2" />
        <path d="M64 80 l9 15 l-12 -3 Z" fill={C.scarfDeep} stroke={C.ink} strokeWidth="1.8" strokeLinejoin="round" />
        <path d="M58 81 l-3 13 l9 -6 Z" fill={C.scarf} stroke={C.ink} strokeWidth="1.8" strokeLinejoin="round" />
      </g>
    );
  const fill = kind === "panda" ? C.saffron : C.teal;
  return (
    <g>
      <path d="M38 72 q22 12 44 0 v6 q-22 12 -44 0 Z" fill={fill} stroke={C.ink} strokeWidth="2" />
      {kind !== "panda" && <path d="M66 78 l6 16 l-10 -4 Z" fill={C.teal} stroke={C.ink} strokeWidth="1.8" />}
      {kind === "panda" && <path d="M44 78 l-4 14 l9 -5 Z" fill={C.saffronDeep} stroke={C.ink} strokeWidth="1.8" />}
    </g>
  );
}

function Camera() {
  return (
    <g>
      <rect x="49" y="88" width="22" height="15" rx="3" fill={C.tealDeep} stroke={C.ink} strokeWidth="2" />
      <circle cx="60" cy="95.5" r="4.5" fill={C.cream} stroke={C.ink} strokeWidth="1.8" />
      <circle cx="60" cy="95.5" r="1.8" fill={C.ink} />
    </g>
  );
}

function Head({ kind }: { kind: CompanionId }) {
  if (kind === "rahii")
    return (
      <g>
        <ellipse cx="60" cy="50" rx="28" ry="26" fill={C.blue} stroke={C.ink} strokeWidth="2.5" />
        <path d="M37 54 q4 -16 23 -14 q19 -2 23 14 q-2 16 -23 17 q-21 -1 -23 -17 Z" fill={C.cream} />
      </g>
    );
  if (kind === "panda")
    return (
      <g>
        <circle cx="37" cy="30" r="9" fill={C.ink} />
        <circle cx="83" cy="30" r="9" fill={C.ink} />
        <ellipse cx="60" cy="50" rx="28" ry="25" fill={C.white} stroke={C.ink} strokeWidth="2.5" />
        <ellipse cx="47" cy="51" rx="8" ry="10" fill={C.ink} transform="rotate(-18 47 51)" />
        <ellipse cx="73" cy="51" rx="8" ry="10" fill={C.ink} transform="rotate(18 73 51)" />
      </g>
    );
  return (
    <g>
      <path d="M36 38 L38 14 L54 28 Z" fill={C.orange} stroke={C.ink} strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M84 38 L82 14 L66 28 Z" fill={C.orange} stroke={C.ink} strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M41 32 L40 20 L49 28 Z M79 32 L80 20 L71 28 Z" fill={C.blush} />
      <ellipse cx="60" cy="50" rx="28" ry="24" fill={C.orange} stroke={C.ink} strokeWidth="2.5" />
      <path d="M52 30 l2 8 M60 28 v9 M68 30 l-2 8" stroke={C.orangeDeep} strokeWidth="2.5" strokeLinecap="round" />
      <ellipse cx="60" cy="60" rx="13" ry="9" fill={C.cream} />
    </g>
  );
}

function Headwear({ kind }: { kind: CompanionId }) {
  if (kind === "rahii")
    return (
      <g>
        <path d="M26 38 q34 -12 68 0 q-4 6 -34 6 q-30 0 -34 -6 Z" fill={C.hatDeep} stroke={C.ink} strokeWidth="2" strokeLinejoin="round" />
        <path d="M38 37 q2 -22 22 -23 q20 1 22 23 q-22 6 -44 0 Z" fill={C.hat} stroke={C.ink} strokeWidth="2" strokeLinejoin="round" />
        <path d="M39 33 q21 6 42 0" stroke={C.leatherDeep} strokeWidth="3" fill="none" />
        <circle cx="60" cy="27" r="5.2" fill={C.badge} stroke={C.ink} strokeWidth="1.5" />
        <path d="M60 23 L61.3 27 L60 31 L58.7 27 Z M56 27 L60 25.7 L64 27 L60 28.3 Z" fill={C.ink} />
      </g>
    );
  if (kind === "panda")
    return (
      <g>
        <ellipse cx="60" cy="31" rx="36" ry="7" fill={C.khaki} stroke={C.ink} strokeWidth="2.2" />
        <path d="M40 31 q2 -20 20 -20 q18 0 20 20 Z" fill={C.khaki} stroke={C.ink} strokeWidth="2.2" />
        <path d="M41 27 q19 5 38 0" stroke={C.khakiDeep} strokeWidth="4" fill="none" />
      </g>
    );
  return null;
}

function Face({
  eyes, brows, mouth, kind, thinking, cool,
}: {
  eyes: string; brows: string; mouth: string; kind: CompanionId; thinking: boolean; cool: boolean;
}) {
  const ey = 50;
  const pupilFill = kind === "panda" ? C.white : C.ink;
  const lid = kind === "panda" ? C.white : C.ink;
  return (
    <g>
      {cool ? (
        <g>
          <path d="M38 46 h18 l-2 9 h-14 Z M64 46 h18 l-2 9 h-14 Z" fill={C.ink} />
          <path d="M56 48 h8" stroke={C.ink} strokeWidth="2" />
        </g>
      ) : (
        [48, 72].map((cx) =>
          eyes === "closed" ? (
            <path key={cx} d={`M${cx - 5} ${ey + 1} q5 3 10 0`} stroke={lid} strokeWidth="2.6" strokeLinecap="round" fill="none" />
          ) : eyes === "happy" ? (
            <path key={cx} d={`M${cx - 5} ${ey + 2} q5 -7 10 0`} stroke={lid} strokeWidth="2.6" strokeLinecap="round" fill="none" />
          ) : (
            <g key={cx}>
              {kind === "rahii" && <ellipse cx={cx} cy={ey} rx={eyes === "wide" ? 8 : 7.2} ry={eyes === "wide" ? 9 : 8.2} fill={C.white} stroke={C.ink} strokeWidth="1.4" />}
              {kind === "rahii" && <ellipse cx={cx + 0.6} cy={ey + 0.6} rx={eyes === "wide" ? 6 : 5.4} ry={eyes === "wide" ? 7 : 6.4} fill="#8a4b1c" />}
              <ellipse cx={cx + (kind === "rahii" ? 0.6 : 0)} cy={ey + (kind === "rahii" ? 0.6 : 0)} rx={eyes === "wide" ? 5 : 4.2} ry={eyes === "wide" ? 6 : 5.2} fill={pupilFill} />
              <motion.circle cx={cx + 1.4} cy={ey - (eyes === "up" ? 3 : 1.8)} r="1.5" fill={kind === "panda" ? C.ink : C.white}
                animate={thinking ? { cx: [cx - 0.5, cx + 2, cx - 0.5], transition: { duration: 2.4, repeat: Infinity } } : undefined} />
            </g>
          ),
        )
      )}
      <g stroke={kind === "panda" ? C.ink : C.ink} strokeWidth="2.2" strokeLinecap="round" fill="none">
        {brows === "raised" && <><path d="M42 39 q6 -4 12 0" /><path d="M66 40 h12" /></>}
        {brows === "worried" && <><path d="M42 41 L54 38" /><path d="M66 38 L78 41" /></>}
      </g>
      <circle cx="40" cy="58" r="3.5" fill={C.blush} opacity="0.7" />
      <circle cx="80" cy="58" r="3.5" fill={C.blush} opacity="0.7" />
      {kind === "rahii" ? (
        <g>
          <path d="M53 56 Q60 53 67 56 L60 64 Z" fill={C.beak} stroke={C.ink} strokeWidth="1.8" strokeLinejoin="round" />
          {(mouth === "open") && <path d="M55 60 L65 60 L60 67 Z" fill={C.orangeDeep} stroke={C.ink} strokeWidth="1.5" />}
        </g>
      ) : (
        <g stroke={C.ink} strokeWidth="2" strokeLinecap="round" fill="none">
          <path d={kind === "panda" ? "M57 56 h6 l-3 3 Z" : "M58 57 h4 l-2 2.5 Z"} fill={C.ink} />
          {mouth === "smile" && <path d="M54 61 q3 3 6 0 q3 3 6 0" />}
          {mouth === "small" && <path d="M57 62 h6" />}
          {mouth === "open" && <path d="M54 61 q6 9 12 0 Z" fill={C.blush} />}
          {mouth === "flat" && <path d="M55 62 h10" />}
          {mouth === "wavy" && <path d="M54 62 q3 -2 6 0 q3 2 6 0" />}
          {kind === "meowchu" && <path d="M38 58 h-9 M38 62 l-8 2 M82 58 h9 M82 62 l8 2" strokeWidth="1.4" />}
        </g>
      )}
    </g>
  );
}

function Tail({ live }: { live: boolean }) {
  return (
    <motion.path d="M84 118 q26 -4 22 -30 q-2 -8 -8 -6" stroke={C.orange} strokeWidth="9" strokeLinecap="round" fill="none"
      style={{ originX: "84px", originY: "118px" }}
      animate={live ? { rotate: [0, 6, 0, -4, 0], transition: { duration: 3.5, repeat: Infinity, ease: "easeInOut" } } : undefined} />
  );
}

function ThinkingDots({ live }: { live: boolean }) {
  return (
    <g fill="#5e6b69">
      {[0, 1, 2].map((i) => (
        <motion.circle key={i} cx={92 + i * 8} cy={18 - i * 4} r={2 + i * 0.8}
          animate={live ? { opacity: [0.2, 1, 0.2], transition: { duration: 1.4, repeat: Infinity, delay: i * 0.25 } } : undefined} />
      ))}
    </g>
  );
}

function Zzz({ live }: { live: boolean }) {
  return (
    <motion.text x="88" y="22" fontSize="14" fontWeight="700" fill="#5e6b69" fontFamily="var(--font-display)"
      animate={live ? { y: [24, 14], opacity: [0, 1, 0], transition: { duration: 2.6, repeat: Infinity } } : undefined}>
      z<tspan fontSize="10" dy="-6">z</tspan>
    </motion.text>
  );
}

function Confetti() {
  const bits = [
    { x: 20, c: C.saffron }, { x: 34, c: C.teal }, { x: 86, c: C.saffron }, { x: 100, c: C.teal }, { x: 60, c: C.orangeDeep },
  ];
  return (
    <g>
      {bits.map((b, i) => (
        <motion.rect key={i} x={b.x} y={10} width="4" height="7" rx="1" fill={b.c}
          initial={{ y: 0, opacity: 0, rotate: 0 }}
          animate={{ y: [0, 40], opacity: [0, 1, 0], rotate: 180, transition: { duration: 1.3, delay: i * 0.08 } }} />
      ))}
    </g>
  );
}
