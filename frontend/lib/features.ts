/** Feature switches (D-039). Rahii is switched off: every Rahii mount renders nothing, and the code, artwork,
 * modes, lines and engine stay in the repository unchanged. To bring Rahii back, set NEXT_PUBLIC_RAHII=on at build
 * time (or change the default here); the summon invitation, settings and companion card then return as in D-038. */
export const RAHII_ENABLED: boolean = process.env.NEXT_PUBLIC_RAHII === "on";
