/** Rahii's expressions as data (D-024). Each one is a handful of numbers set as CSS custom properties on the SVG
 * root; every part reads only its own variables and eases between values, so changing mood never swaps the
 * drawing. Pure: no React. Units: look -1…1 (pupil travel inside the eye), lid 0 open … 1 closed, happy 0|1
 * (arc eyes), brow px up(-)/down(+), browTilt deg (+ = worried, inner ends up), beak px open, head deg tilt,
 * wings deg raised outward (+) or tucked (-), lean deg, cheek blush opacity. */
import type { CSSProperties } from "react";
import type { ExpressionId } from "../engine/types.ts";

export type ExpressionVars = {
  lookX: number; lookY: number; lid: number; happy: 0 | 1; browY: number; browTilt: number; beak: number;
  head: number; wingL: number; wingR: number; lean: number; cheek: number;
};

const BASE: ExpressionVars = { lookX: 0, lookY: 0, lid: 0.04, happy: 0, browY: 0, browTilt: 0, beak: 0, head: 0,
  wingL: 0, wingR: 0, lean: 0, cheek: 0.55 };

export const EXPRESSIONS: Record<ExpressionId, ExpressionVars> = {
  neutral: BASE,
  curious: { ...BASE, lookX: 0.6, lookY: -0.2, lid: 0, browY: -2.5, browTilt: -4, beak: 0.8, head: -8 },
  thinking: { ...BASE, lookX: -0.5, lookY: -0.8, lid: 0.22, browY: -1, browTilt: 6, head: 6, cheek: 0.4 },
  excited: { ...BASE, lid: 0, browY: -3, beak: 2.2, head: -3, wingL: 14, wingR: 14, cheek: 0.8 },
  happy: { ...BASE, lid: 0, happy: 1, browY: -2, beak: 1.4, head: 4, wingL: 6, wingR: 6, cheek: 0.9 },
  confident: { ...BASE, lid: 0.2, browTilt: -6, beak: 0.4, head: -2, cheek: 0.6 },
  concerned: { ...BASE, lookY: 0.3, lid: 0.15, browY: -1.5, browTilt: 14, beak: 0.4, head: 5, wingL: -6, wingR: -6, lean: 2, cheek: 0.3 },
  sad: { ...BASE, lookY: 0.6, lid: 0.42, browTilt: 18, head: 8, wingL: -10, wingR: -10, lean: 4, cheek: 0.2 },
  sleepy: { ...BASE, lookY: 0.4, lid: 0.86, head: 7, wingL: -4, wingR: -4, cheek: 0.4 },
  focused: { ...BASE, lookX: 0.2, lookY: 0.25, lid: 0.3, browY: 1, browTilt: -10 },
  attentive: { ...BASE, lookX: 0.4, lookY: 0.1, lid: 0, browY: -1.5, head: -4 },
};

/** The expression as CSS custom properties for the SVG root. */
export function expressionStyle(id: ExpressionId): CSSProperties {
  const v = EXPRESSIONS[id];
  return {
    "--rh-look-x": v.lookX, "--rh-look-y": v.lookY, "--rh-lid": v.lid, "--rh-happy": v.happy,
    "--rh-brow-y": v.browY, "--rh-brow-tilt": v.browTilt, "--rh-beak": v.beak, "--rh-head": v.head,
    "--rh-wing-l": v.wingL, "--rh-wing-r": v.wingR, "--rh-lean": v.lean, "--rh-cheek": v.cheek,
  } as CSSProperties;
}

/** Colours from the character sheet; the rim light is the Night Route gold so Rahii sits in the night scene. */
export const PALETTE = {
  crownHi: "#9cc0f2", crown: "#6593dc", crownShade: "#3f68b4", wing: "#3f6cbc", wingHi: "#7fa6e6", wingDark: "#2d528f",
  body: "#5583d0", face: "#fbf2e4", lid: "#f7ead8", chest: "#f6ecdd", fluff: "#fffaf2", featherLine: "#e6d4bb",
  ink: "#3a2416", brow: "#7a5236", irisOuter: "#3b1a08", irisInner: "#b8692c", pupil: "#170b05", cheek: "#ff8f9e",
  beak: "#f5a83e", beakLow: "#dc8a2c", beakHi: "#ffe0a6", mouth: "#5a1e10", feet: "#f5a83e", feetShade: "#d4822a",
  scarf: "#e8692d", scarfHi: "#f58a4c", scarfShade: "#c4521f", knot: "#d95e25",
  hat: "#b98a4a", hatHi: "#d8ad6c", hatDent: "#9c7038", brim: "#c99a56", brimUnder: "#8f6a35", band: "#6e4420",
  badge: "#e9c46a", leather: "#8a5a2b", leatherHi: "#9b6a36", leatherDark: "#6e4420", pocket: "#7a4c22",
  bedroll: "#a8763f", rim: "#dcb76c", shadow: "#02060f",
} as const;
