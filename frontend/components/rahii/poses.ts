/** Rahii pose table (DESIGN.md §9). Core poses: idle, thinking, celebrating, concerned. Other states reuse
 * them with brow/eye/cap variants until extra poses are drawn. */
export type RahiiState =
  | "idle" | "thinking" | "celebrating" | "concerned"
  | "waking" | "listening" | "confused" | "found" | "explaining" | "working" | "relieved" | "resting";

export type Pose = {
  base: "idle" | "thinking" | "celebrating" | "concerned";
  cap: "saffron" | "teal" | "warning" | "muted";
  eyes: "open" | "up" | "happy" | "closed" | "wide";
  brows: "neutral" | "raised" | "worried" | "flat";
  mouth: "smile" | "small" | "open" | "flat" | "wavy";
  label: string;
};

export const POSES: Record<RahiiState, Pose> = {
  idle: { base: "idle", cap: "saffron", eyes: "open", brows: "neutral", mouth: "smile", label: "Rahii is ready" },
  thinking: { base: "thinking", cap: "saffron", eyes: "up", brows: "raised", mouth: "small", label: "Rahii is thinking" },
  celebrating: { base: "celebrating", cap: "teal", eyes: "happy", brows: "neutral", mouth: "open", label: "Rahii is celebrating" },
  concerned: { base: "concerned", cap: "warning", eyes: "open", brows: "worried", mouth: "flat", label: "Rahii is concerned" },
  waking: { base: "idle", cap: "muted", eyes: "closed", brows: "flat", mouth: "small", label: "Rahii is waking up" },
  listening: { base: "idle", cap: "saffron", eyes: "wide", brows: "raised", mouth: "small", label: "Rahii is listening" },
  confused: { base: "thinking", cap: "saffron", eyes: "open", brows: "raised", mouth: "wavy", label: "Rahii is unsure" },
  found: { base: "idle", cap: "teal", eyes: "wide", brows: "raised", mouth: "open", label: "Rahii found routes" },
  explaining: { base: "idle", cap: "saffron", eyes: "open", brows: "neutral", mouth: "open", label: "Rahii is explaining" },
  working: { base: "thinking", cap: "saffron", eyes: "open", brows: "flat", mouth: "small", label: "Rahii is working" },
  relieved: { base: "idle", cap: "teal", eyes: "happy", brows: "neutral", mouth: "smile", label: "Rahii is relieved" },
  resting: { base: "idle", cap: "muted", eyes: "closed", brows: "flat", mouth: "smile", label: "Rahii is resting" },
};
