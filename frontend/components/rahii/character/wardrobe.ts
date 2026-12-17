/** Rahii's wardrobe data (D-038), kept free of JSX so the engine and unit tests can import it. Drawings: outfits.tsx. */
export type OutfitId = "explorer" | "mountain" | "beach" | "train" | "sky" | "adventure" | "sleepy" | "celebration" | "rainy";

export const OUTFITS: OutfitId[] = ["explorer", "mountain", "beach", "train", "sky", "adventure", "sleepy", "celebration", "rainy"];

export const OUTFIT_LABEL: Record<OutfitId, string> = {
  explorer: "Explorer", mountain: "Mountain Buddy", beach: "Beach Buddy", train: "Train Traveller", sky: "Sky Hopper",
  adventure: "Adventure", sleepy: "Sleepy Traveller", celebration: "Celebration", rainy: "Rainy Day",
};

/** Neck piece colours per outfit: [main, highlight, shade, knot]. */
export const SCARF: Record<OutfitId, [string, string, string, string]> = {
  explorer: ["#e8692d", "#f58a4c", "#c4521f", "#d95e25"],
  mountain: ["#b8324a", "#d4506a", "#8f2338", "#a42a40"],
  beach: ["#f2b33d", "#ffd177", "#cf8f22", "#e0a02e"],
  train: ["#2f6b5a", "#4b8f7b", "#1f4d40", "#285e4f"],
  sky: ["#f4efe5", "#ffffff", "#d8cdb8", "#e6dccb"],
  adventure: ["#e8692d", "#f58a4c", "#c4521f", "#d95e25"],
  sleepy: ["#8c86c9", "#a9a4de", "#6c66a8", "#7a74b8"],
  celebration: ["#e0a72e", "#f6cd6a", "#b9811c", "#cf9424"],
  rainy: ["#f2c230", "#ffdc6b", "#c99a14", "#e0b020"],
};

/** Which outfits keep the explorer hat and leather pack. */
export const keepsHat = (o: OutfitId) => o === "explorer" || o === "adventure";
export const keepsPack = (o: OutfitId) => o !== "beach" && o !== "sleepy";

