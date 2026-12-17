"use client";
/** Rahii, drawn once as named parts (D-024, character sheet in prompts/UI2): a small blue explorer bird with a
 * cream face and chest, big glossy brown eyes (iris, pupil, two catchlights, eyelid), a small two-part orange beak,
 * an explorer hat with a compass badge, an orange knotted scarf, a leather pack with a bedroll, round blue wings and
 * orange feet.
 *
 * Proportions follow a chibi build (big round head, small round body, eyes set low and wide), with soft gradient
 * shading, a gloss highlight and gradient blush, the same approach that makes Placey (ONEstopPlacement) read as cute.
 *
 * Expressions are CSS custom properties on the root (character/expressions.ts); motions are CSS keyframes on single
 * parts, chosen by `data-rh-motions` (app/rahii.css). Layers own one transform each: .rh-figure (lean) ›
 * .rh-move (hops, bounces) › .rh-float (idle float; the feet stay on the ground) › parts. Gradients only: no filters,
 * no glow, no emoji. viewBox 120×140, same as the old companion. */
import { memo, useId, type CSSProperties } from "react";
import type { ExpressionId, MotionId } from "../engine/types.ts";
import { PALETTE as P, expressionStyle } from "./expressions.ts";
import { Headwear, OutfitBehind, OutfitFront } from "./outfits.tsx";
import { SCARF, keepsHat, keepsPack, type OutfitId } from "./wardrobe.ts";

type Props = {
  expression: ExpressionId;
  motions?: MotionId[];
  /** Changes when a new reaction starts so one-shot motions replay. */
  motionKey?: number | string | null;
  size?: number;
  paused?: boolean;
  reduced?: boolean;
  /** Negative delay so several Rahiis never blink in step. */
  blinkDelayMs?: number;
  className?: string;
  style?: CSSProperties;
  label?: string;
  dataAttrs?: Record<string, string | undefined>;
  /** Travel outfit (D-038). The body never changes; only headwear, scarf colour and one prop do. */
  outfit?: OutfitId;
};

const g = (uid: string, name: string) => `url(#${uid}-${name})`;

function Defs({ uid, outfit }: { uid: string; outfit: OutfitId }) {
  const sc = SCARF[outfit];
  return (
    <defs>
      <radialGradient id={`${uid}-crown`} cx="36%" cy="26%" r="80%">
        <stop offset="0%" stopColor={P.crownHi} />
        <stop offset="55%" stopColor={P.crown} />
        <stop offset="100%" stopColor={P.crownShade} />
      </radialGradient>
      <radialGradient id={`${uid}-body`} cx="40%" cy="22%" r="85%">
        <stop offset="0%" stopColor={P.crownHi} />
        <stop offset="60%" stopColor={P.body} />
        <stop offset="100%" stopColor={P.crownShade} />
      </radialGradient>
      <radialGradient id={`${uid}-face`} cx="45%" cy="30%" r="75%">
        <stop offset="0%" stopColor="#fffdf8" />
        <stop offset="100%" stopColor={P.face} />
      </radialGradient>
      <radialGradient id={`${uid}-wing`} cx="35%" cy="20%" r="90%">
        <stop offset="0%" stopColor={P.wingHi} />
        <stop offset="100%" stopColor={P.wing} />
      </radialGradient>
      <linearGradient id={`${uid}-iris`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor={P.irisOuter} />
        <stop offset="100%" stopColor={P.irisInner} />
      </linearGradient>
      <radialGradient id={`${uid}-blush`} cx="50%" cy="50%" r="50%">
        <stop offset="0%" stopColor={P.cheek} stopOpacity="0.95" />
        <stop offset="100%" stopColor={P.cheek} stopOpacity="0" />
      </radialGradient>
      <linearGradient id={`${uid}-hat`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor={P.hatHi} />
        <stop offset="100%" stopColor={P.hat} />
      </linearGradient>
      <linearGradient id={`${uid}-scarf`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor={sc[1]} />
        <stop offset="100%" stopColor={sc[0]} />
      </linearGradient>
    </defs>
  );
}

function Eye({ cx, cy, clip, uid, side }: { cx: number; cy: number; clip: string; uid: string; side: "l" | "r" }) {
  const rx = 9.6, ry = 10.8;
  const out = side === "l" ? -1 : 1; // outer corner direction
  return (
    <g className="rh-eye">
      <defs>
        <clipPath id={clip}><ellipse cx={cx} cy={cy} rx={rx} ry={ry} /></clipPath>
      </defs>
      <g className="rh-eye-open rh-part">
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="#fffdf8" />
        <g clipPath={`url(#${clip})`}>
          <g className="rh-gaze rh-part">
            <circle cx={cx} cy={cy + 0.6} r={8.9} fill={g(uid, "iris")} />
            <circle cx={cx} cy={cy + 0.6} r={4.9} fill={P.pupil} />
            <circle cx={cx - 3.1} cy={cy - 3.6} r={3.5} fill="#fff" />
            <circle cx={cx + 3.3} cy={cy + 3.6} r={1.7} fill="#fff" opacity={0.9} />
            <circle cx={cx + 3.4} cy={cy - 4.4} r={0.9} fill="#fff" opacity={0.8} />
          </g>
          {/* eyelid: face-coloured, with a lash edge that keeps its width while the lid scales */}
          <g className="rh-lid rh-part">
            <path d={`M${cx - rx - 1},${cy - ry - 1} h${2 * rx + 2} v${2 * ry + 2} h${-(2 * rx + 2)} Z`} fill={P.lid} />
            <path d={`M${cx - rx - 1},${cy + ry + 1} Q${cx},${cy + ry + 2.2} ${cx + rx + 1},${cy + ry + 1}`} fill="none" stroke={P.ink}
              strokeWidth={1.8} strokeLinecap="round" vectorEffect="non-scaling-stroke" />
          </g>
        </g>
        {/* one small lash at the outer corner: friendly, not stern */}
        <path d={`M${cx + out * 7.6},${cy - 6.6} q${out * 2.6},-1.4 ${out * 3.6},-3.6`} fill="none" stroke={P.ink} strokeWidth={1.4} strokeLinecap="round" />
      </g>
      <path className="rh-eye-happy rh-part" d={`M${cx - 7.4},${cy + 1.8} Q${cx},${cy - 7.6} ${cx + 7.4},${cy + 1.8}`} fill="none"
        stroke={P.ink} strokeWidth={2.6} strokeLinecap="round" />
    </g>
  );
}

function Pack() {
  return (
    <g className="rh-pack">
      <rect x={20} y={84} width={24} height={9} rx={4.5} fill={P.bedroll} />
      <ellipse cx={21.5} cy={88.5} rx={2.6} ry={4.4} fill={P.leather} />
      <rect x={26} y={84} width={1.8} height={9} fill={P.leatherDark} />
      <rect x={37} y={84} width={1.8} height={9} fill={P.leatherDark} />
      <path d="M26,92 L42,92 Q46,92 46,96 L46,118 Q46,123 41,123 L27,123 Q22,123 22,118 L22,96 Q22,92 26,92 Z" fill={P.leather} />
      <path d="M23,96 L45,96 L45,104 Q34,108 23,104 Z" fill={P.leatherHi} />
      <rect x={32} y={102.5} width={4} height={4} rx={1} fill={P.badge} />
    </g>
  );
}

function Feet() {
  const foot = (x: number) => (
    <g key={x}>
      <ellipse cx={x} cy={131.5} rx={5.6} ry={3} fill={P.feet} />
      <path d={`M${x - 2},130 v2.6 M${x + 2},130 v2.6`} stroke={P.feetShade} strokeWidth={1} strokeLinecap="round" />
    </g>
  );
  return <g className="rh-feet">{foot(51)}{foot(69)}</g>;
}

function Torso({ uid }: { uid: string }) {
  return (
    <g className="rh-torso">
      {/* tail feathers peeking out at the back */}
      <path d="M80,118 L94,124 L88,126 L92,131 L79,126 Z" fill={P.wingDark} />
      <ellipse cx={60} cy={109} rx={26} ry={22} fill={g(uid, "body")} />
      <ellipse cx={60} cy={112} rx={17.5} ry={16.5} fill={g(uid, "face")} />
      {/* chest fluff */}
      <path d="M45,101 q3.75,-5 7.5,0 q3.75,-5 7.5,0 q3.75,-5 7.5,0 q3.75,-5 7.5,0 Q60,92 45,101 Z" fill={P.fluff} />
      <path d="M53,112 q2.5,2.5 5,0 M62,118 q2.5,2.5 5,0 M52,121 q2,2 4,0" fill="none" stroke={P.featherLine} strokeWidth={0.9} strokeLinecap="round" />
      {/* pack straps */}
      <g stroke={P.leatherDark} strokeWidth={3} strokeLinecap="round" fill="none">
        <path d="M43,96 C44,104 44,112 42,119" />
        <path d="M77,96 C76,104 76,112 78,118" />
      </g>
      <rect x={41.5} y={106} width={4} height={3.4} rx={1} fill={P.badge} />
      <rect x={74.5} y={105} width={4} height={3.4} rx={1} fill={P.badge} />
    </g>
  );
}

function Wing({ side, uid }: { side: "l" | "r"; uid: string }) {
  const m = side === "l" ? 1 : -1;
  const x = (v: number) => (side === "l" ? v : 120 - v);
  return (
    <g className={`rh-wing rh-wing-${side} rh-part`}>
      <path d={`M${x(40)},95 C${x(31)},98 ${x(28)},110 ${x(32)},120 C${x(34)},124 ${x(38.5)},122.5 ${x(40.5)},118 C${x(44)},110 ${x(44.5)},100 ${x(40)},95 Z`}
        fill={g(uid, "wing")} />
      <path d={`M${x(33)},111 q${3.5 * m},1.6 ${7 * m},-0.8 M${x(33.5)},116 q${3 * m},1.4 ${6 * m},-0.8`} fill="none" stroke={P.wingDark} strokeWidth={1.1} strokeLinecap="round" />
    </g>
  );
}

function Scarf({ uid, outfit }: { uid: string; outfit: OutfitId }) {
  const [main, , shade, knot] = SCARF[outfit];
  return (
    <g className="rh-scarf">
      <path d="M38,85 C46,93 74,93 82,85 C83.5,89 82.5,93 80,95.5 C70,101 50,101 40,95.5 C37.5,93 36.5,89 38,85 Z" fill={g(uid, "scarf")} />
      <path d="M42,95 C52,99 68,99 78,95" fill="none" stroke={shade} strokeWidth={1.3} strokeLinecap="round" />
      <g className="rh-scarf-tails">
        <path d="M67,97 C65,104 67,109 63,115 L71,111.5 C73,105 73,101 71,97 Z" fill={main} />
        <path d="M71,97 C76,102 78,106 81,111 L74.5,110 C72.5,105.5 71,102 69,98 Z" fill={shade} />
      </g>
      <ellipse cx={69.5} cy={96.5} rx={4.6} ry={3.8} fill={knot} />
    </g>
  );
}

function Hat({ uid }: { uid: string }) {
  return (
    <g className="rh-hat">
      {/* perched with a slight tilt: the tilt lives on the inner group so hat motions keep their own transform */}
      <g transform="rotate(-6 60 27)">
        <path d="M42,25 C42,11.5 50.5,4 60,4 C69.5,4 78,11.5 78,25 Z" fill={g(uid, "hat")} />
        <path d="M46,21 C47,13 52,8.5 58,7.8" fill="none" stroke="#f1d39a" strokeWidth={1.6} strokeLinecap="round" opacity={0.8} />
        <path d="M52,8.6 Q60,13.5 68,8.6" fill="none" stroke={P.hatDent} strokeWidth={1} />
        <path d="M42.3,20.5 C49,23 71,23 77.7,20.5 L78,25 C71,27.6 49,27.6 42,25 Z" fill={P.band} />
        <path d="M23,28 C27,21.5 44,22.5 60,22.5 C76,22.5 93,21.5 97,28 C93,33 76,31.8 60,31.8 C44,31.8 27,33 23,28 Z" fill={P.brim} />
        <path d="M27,29 C42,32.5 78,32.5 93,29 C80,34.5 40,34.5 27,29 Z" fill={P.brimUnder} />
        <circle cx={60} cy={14.5} r={4.8} fill={P.badge} stroke={P.leather} strokeWidth={0.9} />
        <path d="M60,10.6 L61.1,14.5 L60,18.4 L58.9,14.5 Z" fill={P.band} />
        <path d="M56.1,14.5 L60,13.4 L63.9,14.5 L60,15.6 Z" fill={P.band} opacity={0.75} />
        <circle cx={60} cy={14.5} r={0.8} fill="#fff8e0" />
      </g>
    </g>
  );
}

function Head({ uid, outfit }: { uid: string; outfit: OutfitId }) {
  return (
    <g className="rh-head-bob">
      <g className="rh-head rh-part">
        <ellipse cx={60} cy={57} rx={37} ry={33.5} fill={g(uid, "crown")} />
        <path d="M60,36 C79,36 92,48 92,62 C92,78 78,88 60,88 C42,88 28,78 28,62 C28,48 41,36 60,36 Z" fill={g(uid, "face")} />
        <path d="M31,50 C33,42 39,37 45,35" fill="none" stroke="#fff" strokeWidth={2} strokeLinecap="round" opacity={0.35} />
        {/* a little forelock of crown feathers curling out under the hat brim */}
        <path d="M50,31 C46.5,36.5 49.5,42 55,40.5 C51.8,39 51.2,35.5 54,31 Z" fill={P.crown} />
        <ellipse className="rh-cheek rh-part" cx={34.5} cy={73} rx={7.5} ry={5} fill={g(uid, "blush")} />
        <ellipse className="rh-cheek rh-part" cx={85.5} cy={73} rx={7.5} ry={5} fill={g(uid, "blush")} />
        <Eye cx={45.5} cy={62} clip={`${uid}-el`} uid={uid} side="l" />
        <Eye cx={74.5} cy={62} clip={`${uid}-er`} uid={uid} side="r" />
        <path className="rh-brow rh-brow-l rh-part" d="M40,46.8 Q45.5,44.6 51,46.2" fill="none" stroke={P.brow} strokeWidth={1.5} strokeLinecap="round" />
        <path className="rh-brow rh-brow-r rh-part" d="M69,46.2 Q74.5,44.6 80,46.8" fill="none" stroke={P.brow} strokeWidth={1.5} strokeLinecap="round" />
        <g className="rh-beak">
          <path d="M56,75 Q60,79 64,75 Z" fill={P.mouth} />
          <path className="rh-beak-low rh-part" d="M55.6,75 Q60,80.5 64.4,75 Q60,77.2 55.6,75 Z" fill={P.beakLow} />
          <path d="M54,74.4 C55.8,70.6 64.2,70.6 66,74.4 C64.4,77.4 61.8,79 60,79.4 C58.2,79 55.6,77.4 54,74.4 Z" fill={P.beak} />
          <ellipse cx={58.4} cy={72.8} rx={2.2} ry={0.9} fill={P.beakHi} opacity={0.9} />
        </g>
        {keepsHat(outfit) ? <Hat uid={uid} /> : <Headwear outfit={outfit} />}
      </g>
    </g>
  );
}

function RahiiSvgImpl({ expression, motions = [], motionKey = null, size = 120, paused = false, reduced = false,
  blinkDelayMs = 0, className, style, label, dataAttrs, outfit = "explorer" }: Props) {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  return (
    <svg viewBox="0 0 120 140" width={size} height={(size * 140) / 120} className={`rahii ${className ?? ""}`}
      style={{ ...expressionStyle(expression), "--rh-blink-delay": `${-Math.abs(blinkDelayMs)}ms`, ...style } as CSSProperties}
      role={label ? "img" : undefined} aria-label={label} aria-hidden={label ? undefined : true} focusable="false"
      data-rh-expression={expression} data-rh-outfit={outfit} data-rh-motions={motions.join(" ")}
      data-rh-paused={paused ? "" : undefined} data-rh-reduced={reduced ? "" : undefined} {...dataAttrs}>
      <Defs uid={uid} outfit={outfit} />
      <ellipse className="rh-shadow" cx={60} cy={134.5} rx={26} ry={3.4} fill={P.shadow} opacity={0.35} />
      <g className="rh-figure rh-part">
        <g className="rh-move" key={motionKey ?? "still"}>
          <Feet />
          <g className="rh-float">
            <OutfitBehind outfit={outfit} />
            {keepsPack(outfit) && <Pack />}
            <Torso uid={uid} />
            <Wing side="l" uid={uid} />
            <Wing side="r" uid={uid} />
            <Scarf uid={uid} outfit={outfit} />
            <OutfitFront outfit={outfit} />
            <Head uid={uid} outfit={outfit} />
          </g>
        </g>
      </g>
    </svg>
  );
}

export const RahiiSvg = memo(RahiiSvgImpl);
