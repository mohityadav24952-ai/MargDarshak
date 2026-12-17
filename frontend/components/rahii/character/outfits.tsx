/** Rahii's travel wardrobe (D-038). Every outfit is drawn on the SAME canonical body from RahiiSvg.tsx: only the
 * headwear, the neck piece colour, the back item and one small prop change, so the face, eyes, beak, wings, feet and
 * silhouette never change between modes. Coordinates share RahiiSvg's 120×140 viewBox (head top y≈24, eyes y≈62). */
import type { ReactNode } from "react";

import type { OutfitId } from "./wardrobe.ts";

export { OUTFITS, OUTFIT_LABEL, SCARF, keepsHat, keepsPack, type OutfitId } from "./wardrobe.ts";

/** Drawn behind the body (back items). */
export function OutfitBehind({ outfit }: { outfit: OutfitId }): ReactNode {
  switch (outfit) {
    case "beach": // a striped swim ring around the waist sits behind the wings at the back
      return null;
    case "sleepy": // a soft travel blanket draped behind
      return (
        <g className="rh-out-back">
          <path d="M28,100 C24,112 26,126 34,132 L86,132 C94,126 96,112 92,100 C80,108 40,108 28,100 Z" fill="#c9c4ea" />
          <path d="M30,110 H90 M29,120 H91" stroke="#aaa3dc" strokeWidth={2.2} strokeDasharray="5 4" />
        </g>
      );
    default:
      return null;
  }
}

/** Headwear, drawn inside the head group in place of the explorer hat. */
export function Headwear({ outfit }: { outfit: OutfitId }): ReactNode {
  switch (outfit) {
    case "mountain": // woolly cap with a pom-pom and ear flaps
      return (
        <g className="rh-hat" transform="rotate(-5 60 27)">
          <path d="M30,36 C30,16 44,6 60,6 C76,6 90,16 90,36 C80,30 40,30 30,36 Z" fill="#b8324a" />
          <path d="M34,26 C46,22 74,22 86,26" stroke="#d4506a" strokeWidth={2} fill="none" />
          <path d="M28,36 C40,28 80,28 92,36 L92,41 C80,34 40,34 28,41 Z" fill="#f4efe5" />
          <path d="M30,40 L27,52 Q31,55 35,51 L36,40 Z M90,40 L93,52 Q89,55 85,51 L84,40 Z" fill="#b8324a" />
          <circle cx={60} cy={6} r={6.5} fill="#f4efe5" />
          <path d="M42,16 l4,4 m4,-6 l4,4 m6,-5 l4,4 m4,-2 l4,4" stroke="#f4efe5" strokeWidth={1.6} strokeLinecap="round" />
        </g>
      );
    case "beach": // a floppy sun hat with a ribbon
      return (
        <g className="rh-hat" transform="rotate(-8 60 27)">
          <ellipse cx={60} cy={29} rx={42} ry={8} fill="#f0d99a" />
          <path d="M42,27 C42,13 50,7 60,7 C70,7 78,13 78,27 Z" fill="#f6e3aa" />
          <path d="M42.3,22 C50,25 70,25 77.7,22 L78,27 C70,29.5 50,29.5 42,27 Z" fill="#2fa3a0" />
          <path d="M77,25 q6,4 4,11 M77,25 q9,1 10,8" stroke="#2fa3a0" strokeWidth={2.4} fill="none" strokeLinecap="round" />
          <path d="M22,30 C40,36 80,36 98,30" stroke="#d9bd72" strokeWidth={1.2} fill="none" />
        </g>
      );
    case "train": // a small conductor-style cap
      return (
        <g className="rh-hat" transform="rotate(-6 60 27)">
          <path d="M40,25 C40,14 49,9 60,9 C71,9 80,14 80,25 Z" fill="#1f4d40" />
          <rect x={39} y={21} width={42} height={5} rx={2} fill="#e9c46a" />
          <path d="M40,26 C50,31 80,31 86,27 C82,33 50,34 40,29 Z" fill="#163a30" />
          <rect x={55} y={12} width={10} height={7} rx={2} fill="#e9c46a" />
          <path d="M57,15.5 h6" stroke="#1f4d40" strokeWidth={1.4} />
        </g>
      );
    case "sky": // leather flight cap with goggles pushed up
      return (
        <g className="rh-hat">
          <path d="M28,40 C28,16 44,6 60,6 C76,6 92,16 92,40 C82,32 38,32 28,40 Z" fill="#8a5a2b" />
          <path d="M28,40 L26,54 Q31,57 35,52 L34,38 Z M92,40 L94,54 Q89,57 85,52 L86,38 Z" fill="#8a5a2b" />
          <path d="M30,30 C44,24 76,24 90,30" stroke="#6e4420" strokeWidth={5} fill="none" />
          <circle cx={47} cy={27} r={8} fill="#6e4420" /><circle cx={47} cy={27} r={5.6} fill="#9fd6e6" />
          <circle cx={73} cy={27} r={8} fill="#6e4420" /><circle cx={73} cy={27} r={5.6} fill="#9fd6e6" />
          <path d="M44,24 l3,-2 M70,24 l3,-2" stroke="#fff" strokeWidth={1.4} strokeLinecap="round" />
        </g>
      );
    case "sleepy": // a soft sleep cap with a tassel
      return (
        <g className="rh-hat" transform="rotate(-10 60 27)">
          <path d="M34,32 C36,14 54,4 70,8 C84,12 96,6 100,16 C92,14 86,22 84,32 Z" fill="#8c86c9" />
          <path d="M32,30 C46,25 74,25 88,30 L88,35 C74,30 46,30 32,35 Z" fill="#f4efe5" />
          <circle cx={100} cy={17} r={5} fill="#f4efe5" />
        </g>
      );
    case "celebration": // a tiny crown
      return (
        <g className="rh-hat" transform="rotate(-6 60 27)">
          <path d="M44,28 L42,12 L51,20 L60,8 L69,20 L78,12 L76,28 Z" fill="#e9c46a" stroke="#b9811c" strokeWidth={1.2} strokeLinejoin="round" />
          <rect x={43} y={25} width={34} height={5} rx={2} fill="#cf9424" />
          <circle cx={60} cy={18} r={2.6} fill="#e8692d" /><circle cx={50} cy={22} r={1.8} fill="#2fa3a0" /><circle cx={70} cy={22} r={1.8} fill="#2fa3a0" />
        </g>
      );
    case "rainy": // a yellow rain hat with a long back brim
      return (
        <g className="rh-hat" transform="rotate(-5 60 27)">
          <path d="M44,26 C44,14 51,8 60,8 C69,8 76,14 76,26 Z" fill="#f2c230" />
          <path d="M48,13 C52,10 56,9 59,9" stroke="#ffe48a" strokeWidth={1.8} fill="none" strokeLinecap="round" />
          <path d="M26,30 C32,22 46,24 60,24 C74,24 88,22 94,30 C96,36 90,38 86,36 C76,30 44,30 34,36 C30,38 24,36 26,30 Z" fill="#e8b21f" />
          <path d="M44,25 C52,27 68,27 76,25" stroke="#c99a14" strokeWidth={1.4} fill="none" />
        </g>
      );
    default:
      return null;
  }
}

/** Drawn in front of everything: one small prop per outfit. */
export function OutfitFront({ outfit }: { outfit: OutfitId }): ReactNode {
  switch (outfit) {
    case "explorer":
      return null;
    case "mountain": // a little jacket over the chest
      return (
        <g className="rh-out-front">
          <path d="M36,100 C34,112 36,124 44,130 L58,130 L58,100 Z M84,100 C86,112 84,124 76,130 L62,130 L62,100 Z" fill="#2f6b5a" opacity={0.95} />
          <path d="M58,100 V130 M62,100 V130" stroke="#1f4d40" strokeWidth={1.4} />
          <circle cx={56} cy={110} r={1.2} fill="#e9c46a" /><circle cx={56} cy={120} r={1.2} fill="#e9c46a" />
        </g>
      );
    case "beach": // striped swim ring at the waist
      return (
        <g className="rh-out-front">
          <ellipse cx={60} cy={121} rx={31} ry={8.5} fill="#ff7a6b" />
          <ellipse cx={60} cy={119.5} rx={21} ry={4.6} fill="#5583d0" opacity={0.35} />
          <path d="M33,117 l6,9 M50,113 l3,15 M70,113 l-3,15 M87,117 l-6,9" stroke="#fffaf2" strokeWidth={5} />
        </g>
      );
    case "train": // a ticket pouch with a luggage tag
      return (
        <g className="rh-out-front">
          <path d="M70,104 L84,104 L84,118 L70,118 Z" fill="#a8763f" />
          <path d="M70,104 L84,104 L77,110 Z" fill="#8a5a2b" />
          <path d="M84,108 q6,1 7,8" stroke="#6e4420" strokeWidth={1.2} fill="none" />
          <rect x={86} y={114} width={9} height={12} rx={1.6} fill="#f4efe5" stroke="#b08d4a" strokeWidth={0.8} transform="rotate(14 90 120)" />
        </g>
      );
    case "sky": // a long flying scarf tail streaming back
      return (
        <g className="rh-out-front">
          <path d="M40,94 C30,96 20,92 10,96 C18,100 28,102 40,99 Z" fill="#f4efe5" />
          <path d="M38,97 C30,99 22,104 14,104" stroke="#d8cdb8" strokeWidth={1.2} fill="none" />
        </g>
      );
    case "adventure": // a brass compass held in front
      return (
        <g className="rh-out-front">
          <circle cx={78} cy={114} r={7.5} fill="#e9c46a" stroke="#8a5a2b" strokeWidth={1.4} />
          <circle cx={78} cy={114} r={5.2} fill="#fffaf2" />
          <path d="M78,109.5 L79.4,114 L78,118.5 L76.6,114 Z" fill="#c4521f" />
          <circle cx={78} cy={105.6} r={1.6} fill="none" stroke="#8a5a2b" strokeWidth={1} />
        </g>
      );
    case "sleepy": // a U-shaped neck pillow
      return (
        <g className="rh-out-front">
          <path d="M34,86 C34,100 48,104 60,104 C72,104 86,100 86,86 C86,82 80,81 78,85 C76,93 68,96 60,96 C52,96 44,93 42,85 C40,81 34,82 34,86 Z" fill="#c9c4ea" />
          <path d="M40,92 C48,99 72,99 80,92" stroke="#aaa3dc" strokeWidth={1.4} fill="none" />
        </g>
      );
    case "celebration": // a medal ribbon
      return (
        <g className="rh-out-front">
          <path d="M54,96 L58,110 L62,110 L66,96 Z" fill="#2fa3a0" />
          <circle cx={60} cy={114} r={6} fill="#e9c46a" stroke="#b9811c" strokeWidth={1.2} />
          <path d="M60,110.5 l1.1,2.3 2.5,0.3 -1.8,1.7 0.5,2.5 -2.3,-1.2 -2.3,1.2 0.5,-2.5 -1.8,-1.7 2.5,-0.3 Z" fill="#fff4cf" />
        </g>
      );
    case "rainy": // an umbrella held over the head by the right wing
      return (
        <g className="rh-out-front rh-umbrella">
          <path d="M86,118 L92,22" stroke="#6e4420" strokeWidth={2} strokeLinecap="round" />
          <path d="M86,118 q-1,5 -5,4" stroke="#6e4420" strokeWidth={2} fill="none" strokeLinecap="round" />
          <path d="M54,26 C58,2 126,2 130,26 C124,21 118,21 113,26 C108,21 101,21 92,26 C84,21 77,21 72,26 C66,21 60,21 54,26 Z" fill="#2f6b5a" />
          <path d="M92,6 C86,12 80,19 72,26 M92,6 C98,12 106,19 113,26" stroke="#1f4d40" strokeWidth={1.1} fill="none" />
          <circle cx={92} cy={5} r={1.8} fill="#e9c46a" />
        </g>
      );
  }
}
