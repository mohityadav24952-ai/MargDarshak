import { Fraunces, IBM_Plex_Mono, IBM_Plex_Sans } from "next/font/google";

export const fraunces = Fraunces({ subsets: ["latin"], weight: "variable", variable: "--font-fraunces", display: "swap" });
export const plexSans = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--font-plex-sans", display: "swap" });
export const plexMono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["500"], variable: "--font-plex-mono", display: "swap" });
