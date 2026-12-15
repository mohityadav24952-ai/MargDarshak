"use client";
/** Rahii, drawn to match the approved character sheet (D-023, prompts/UI2): a small blue explorer bird with large
 * warm eyes, cream belly, orange beak and feet, tan explorer hat with the MargDarshak compass badge, saffron
 * scarf and a leather pack with a rolled mat. Soft volumetric shading (gradients, rim light, no black outlines) so
 * it sits in the cinematic scenes. Same 120×140 rig and states as the other companions (CompanionArt): the parent
 * supplies the pose; this file only draws. Decorative; the surrounding text carries meaning. */
import { motion, type TargetAndTransition } from "motion/react";
import { useId } from "react";

type Anim = TargetAndTransition | undefined;

export function RahiiFigure({
  eyes, brows, mouth, thinking, cool, guiding, leftWing, rightWing,
}: {
  eyes: string; brows: string; mouth: string; thinking: boolean; cool: boolean; guiding: boolean; leftWing: Anim; rightWing: Anim;
}) {
  const raw = useId().replace(/:/g, "");
  const g = (s: string) => `${raw}${s}`;
  const u = (s: string) => `url(#${g(s)})`;
  const rim = "#0c1a36";
  return (
    <g>
      <defs>
        <radialGradient id={g("feather")} cx="0.36" cy="0.3" r="0.8">
          <stop offset="0" stopColor="#8db4ee" />
          <stop offset="0.45" stopColor="#4f7fcb" />
          <stop offset="1" stopColor="#24447f" />
        </radialGradient>
        <radialGradient id={g("cream")} cx="0.45" cy="0.3" r="0.75">
          <stop offset="0" stopColor="#fffaf0" />
          <stop offset="0.7" stopColor="#f3e4c8" />
          <stop offset="1" stopColor="#d9c29b" />
        </radialGradient>
        <linearGradient id={g("wing")} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#5f8fd6" />
          <stop offset="0.7" stopColor="#3561a8" />
          <stop offset="1" stopColor="#c9dcf6" />
        </linearGradient>
        <linearGradient id={g("hat")} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#d7a865" />
          <stop offset="1" stopColor="#9a6c35" />
        </linearGradient>
        <linearGradient id={g("brim")} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#c08e4c" />
          <stop offset="1" stopColor="#6e4a20" />
        </linearGradient>
        <linearGradient id={g("scarf")} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#f58a45" />
          <stop offset="1" stopColor="#c4471b" />
        </linearGradient>
        <linearGradient id={g("pack")} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#a8743c" />
          <stop offset="1" stopColor="#5f3c17" />
        </linearGradient>
        <linearGradient id={g("beak")} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffc864" />
          <stop offset="1" stopColor="#e2801d" />
        </linearGradient>
        <radialGradient id={g("iris")} cx="0.45" cy="0.4" r="0.6">
          <stop offset="0" stopColor="#d58a3c" />
          <stop offset="0.6" stopColor="#8a4515" />
          <stop offset="1" stopColor="#3d1a05" />
        </radialGradient>
        <radialGradient id={g("blush")} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#ff9b8a" stopOpacity="0.75" />
          <stop offset="1" stopColor="#ff9b8a" stopOpacity="0" />
        </radialGradient>
        <radialGradient id={g("badge")} cx="0.4" cy="0.35" r="0.7">
          <stop offset="0" stopColor="#fff0bf" />
          <stop offset="1" stopColor="#c89a3e" />
        </radialGradient>
      </defs>

      {/* feet */}
      <g stroke="#e08a22" strokeWidth="3.4" strokeLinecap="round" fill="none">
        <path d="M49 121 l-7 8 M49 121 l-1 10 M49 121 l6 8" />
        <path d="M71 121 l-6 8 M71 121 l1 10 M71 121 l7 8" />
      </g>

      {/* pack behind the left shoulder, rolled mat on top */}
      <g>
        <rect x="14" y="70" width="26" height="40" rx="9" fill={u("pack")} />
        <rect x="16" y="90" width="20" height="13" rx="4" fill="#6c4419" />
        <path d="M18 90 h18" stroke="#d3a35c" strokeWidth="1.2" opacity="0.7" />
        <rect x="9" y="60" width="34" height="13" rx="6.5" fill="#cfa66b" />
        <path d="M15 60 v13 M37 60 v13" stroke="#7b5122" strokeWidth="2" />
        <ellipse cx="9.5" cy="66.5" rx="3" ry="6.2" fill="#b38a52" />
      </g>

      {/* body */}
      <ellipse cx="60" cy="96" rx="29" ry="29" fill={u("feather")} />
      <path d="M41 94 q19 -12 38 0 q2 26 -19 29 q-21 -3 -19 -29 Z" fill={u("cream")} />
      <path d="M50 104 q3 2.4 6 0 M58 110 q3 2.4 6 0 M64 101 q3 2.4 6 0 M53 114 q3 2.4 6 0" stroke="#d8c19a" strokeWidth="1.3"
        fill="none" strokeLinecap="round" />
      {/* pack strap across the chest */}
      <path d="M40 80 q6 14 2 30" stroke="#6c4419" strokeWidth="4" fill="none" strokeLinecap="round" />

      {/* wings: left folded; right raised when guiding (pointing the way) */}
      <motion.g style={{ originX: "36px", originY: "88px" }} animate={leftWing}>
        <path d="M36 84 q-14 10 -12 30 q4 4 9 0 q-2 6 4 6 q6 -10 6 -22 Z" fill={u("wing")} />
      </motion.g>
      <motion.g style={{ originX: "84px", originY: "88px" }} animate={rightWing}>
        <g transform={guiding ? "rotate(-128 84 88)" : undefined}>
          <path d="M84 84 q14 10 12 30 q-4 4 -9 0 q2 6 -4 6 q-6 -10 -6 -22 Z" fill={u("wing")} />
          <path d="M92 108 q2 4 0 8 M88 110 q2 4 0 7" stroke="#dbe8fa" strokeWidth="1.4" fill="none" strokeLinecap="round" />
        </g>
      </motion.g>

      {/* scarf */}
      <path d="M37 74 q23 13 46 0 l1 8 q-24 13 -48 0 Z" fill={u("scarf")} />
      <path d="M62 82 q8 4 12 15 q-7 1 -12 -3 Z" fill="#b8431a" />
      <path d="M57 82 q-6 5 -6 14 q6 -2 10 -7 Z" fill={u("scarf")} />
      <circle cx="60" cy="82" r="4.2" fill="#d9592a" />

      {/* head */}
      <ellipse cx="60" cy="50" rx="31" ry="28" fill={u("feather")} />
      <path d="M33 56 q6 -18 27 -17 q21 -1 27 17 q-3 18 -27 19 q-24 -1 -27 -19 Z" fill={u("cream")} />
      <path d="M34 40 q-4 -2 -5 3 M86 40 q4 -2 5 3" stroke="#8db4ee" strokeWidth="2.2" strokeLinecap="round" fill="none" />

      {/* face */}
      {cool ? (
        <g>
          <path d="M36 45 h20 l-2 10 q-8 3 -16 0 Z M64 45 h20 l-2 10 q-8 3 -16 0 Z" fill="#14213a" />
          <path d="M56 47 h8" stroke="#14213a" strokeWidth="2" />
          <path d="M40 47 l6 0" stroke="#5d7fb8" strokeWidth="1.4" strokeLinecap="round" />
        </g>
      ) : (
        [47, 73].map((cx) =>
          eyes === "closed" ? (
            <path key={cx} d={`M${cx - 6} ${51} q6 4 12 0`} stroke={rim} strokeWidth="2.6" strokeLinecap="round" fill="none" />
          ) : eyes === "happy" ? (
            <path key={cx} d={`M${cx - 6} ${53} q6 -8 12 0`} stroke={rim} strokeWidth="2.6" strokeLinecap="round" fill="none" />
          ) : (
            <g key={cx}>
              <ellipse cx={cx} cy={50} rx={eyes === "wide" ? 9.6 : 8.8} ry={eyes === "wide" ? 11 : 10.2} fill="#ffffff" />
              <ellipse cx={cx + 0.8} cy={51} rx={eyes === "wide" ? 7.4 : 6.8} ry={eyes === "wide" ? 8.6 : 8} fill={u("iris")} />
              <ellipse cx={cx + 1} cy={51.6} rx="3.6" ry="4.4" fill="#120802" />
              <motion.circle cx={cx + 3} cy={eyes === "up" ? 45.5 : 47.2} r="2.4" fill="#ffffff"
                animate={thinking ? { cx: [cx + 1.6, cx + 3.6, cx + 1.6], transition: { duration: 2.4, repeat: Infinity } } : undefined} />
              <circle cx={cx - 2.2} cy={54.6} r="1.1" fill="#ffffff" opacity="0.85" />
            </g>
          ),
        )
      )}
      <g stroke="#24447f" strokeWidth="2.4" strokeLinecap="round" fill="none">
        {brows === "raised" && <><path d="M39 37 q7 -4 13 0" /><path d="M68 37 q7 -4 13 0" /></>}
        {brows === "worried" && <><path d="M40 39 L52 36" /><path d="M68 36 L80 39" /></>}
      </g>
      <ellipse cx="38" cy="60" rx="6" ry="4" fill={u("blush")} />
      <ellipse cx="82" cy="60" rx="6" ry="4" fill={u("blush")} />
      <path d="M52 58 q8 -4 16 0 l-8 9 Z" fill={u("beak")} />
      <path d="M54 59 q6 -2 10 0" stroke="#fff1c4" strokeWidth="1" opacity="0.7" fill="none" />
      {mouth === "open" && <path d="M55 63 q5 6 10 0 Z" fill="#b5501c" />}
      {mouth === "smile" && <path d="M55 64.5 q5 3 10 0" stroke="#b5501c" strokeWidth="1.4" fill="none" strokeLinecap="round" />}
      {mouth === "wavy" && <path d="M55 65 q2.5 -1.5 5 0 q2.5 1.5 5 0" stroke="#b5501c" strokeWidth="1.4" fill="none" />}

      {/* hat: wide brim, domed crown, leather band, compass badge */}
      <ellipse cx="60" cy="33" rx="38" ry="9" fill={u("brim")} />
      <path d="M36 32 q1 -24 24 -25 q23 1 24 25 q-24 7 -48 0 Z" fill={u("hat")} />
      <path d="M37 27 q23 7 46 0 l0.6 5 q-23.6 7 -47.2 0 Z" fill="#5b3a17" />
      <path d="M44 14 q8 -6 18 -5" stroke="#f0cd8c" strokeWidth="2" strokeLinecap="round" opacity="0.55" fill="none" />
      <circle cx="60" cy="21" r="6.2" fill={u("badge")} />
      <path d="M60 15.6 L61.4 20 L65.6 21 L61.4 22 L60 26.4 L58.6 22 L54.4 21 L58.6 20 Z" fill="#5b3a17" />
    </g>
  );
}
