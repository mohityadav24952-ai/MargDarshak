"use client";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

type AuthKind = "token" | "supabase";
export type CompanionId = "rahii" | "panda" | "meowchu";
export type VisualPref = "auto" | "3d" | "2d" | "still";

interface AppState {
  sessionToken: string | null;
  authKind: AuthKind | null;
  demoMode: boolean;
  lastSearchId: string | null;
  backendAwake: boolean;
  /** Chosen travel companion (persisted). */
  companion: CompanionId;
  /** Commons file titles of recently shown backdrops, newest first (no immediate repetition). */
  backdropSeen: string[];
  /** Heritage site ids recently shown (monument-level cooldown), newest first. */
  backdropSitesSeen: string[];
  /** Destination the user is currently planning towards (drives the backdrop). */
  destination: { id: string; name: string } | null;
  /** Visual quality preference (D-023, lib/visual.ts). Always "auto" since D-028 (no user control): the device and
   * the OS reduced-motion / save-data settings decide. The other values stay for the tier logic and its tests. */
  visualPref: VisualPref;
  setVisualPref: (v: VisualPref) => void;
  setCompanion: (c: CompanionId) => void;
  markBackdropSeen: (fileTitle: string, siteId: string) => void;
  setDestination: (d: { id: string; name: string } | null) => void;
  setSession: (token: string | null, kind: AuthKind, demoMode: boolean) => void;
  clearSession: () => void;
  setDemoMode: (v: boolean) => void;
  setLastSearchId: (id: string | null) => void;
  setBackendAwake: (v: boolean) => void;
}

/** localStorage wrapped in try/catch so private browsing still works (§8.4). */
const safeStorage = createJSONStorage(() => ({
  getItem: (k: string) => {
    try { return localStorage.getItem(k); } catch { return null; }
  },
  setItem: (k: string, v: string) => {
    try { localStorage.setItem(k, v); } catch { /* ignore */ }
  },
  removeItem: (k: string) => {
    try { localStorage.removeItem(k); } catch { /* ignore */ }
  },
}));

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      sessionToken: null,
      authKind: null,
      demoMode: true,
      lastSearchId: null,
      backendAwake: false,
      companion: "rahii",
      backdropSeen: [],
      backdropSitesSeen: [],
      destination: null,
      visualPref: "auto",
      setVisualPref: (visualPref) => set({ visualPref }),
      setCompanion: (companion) => set({ companion }),
      markBackdropSeen: (t, site) =>
        set((s) => ({
          backdropSeen: [t, ...s.backdropSeen.filter((x) => x !== t)].slice(0, 20),
          backdropSitesSeen: [site, ...s.backdropSitesSeen.filter((x) => x !== site)].slice(0, 20),
        })),
      setDestination: (destination) => set({ destination }),
      setSession: (token, kind, demoMode) => set({ sessionToken: token, authKind: kind, demoMode }),
      clearSession: () => set({ sessionToken: null, authKind: null }),
      setDemoMode: (v) => set({ demoMode: v }),
      setLastSearchId: (id) => set({ lastSearchId: id }),
      setBackendAwake: (v) => set({ backendAwake: v }),
    }),
    {
      name: "margdarshak",
      storage: safeStorage,
      // The footer Visuals control was removed (D-028): the device decides, so an old stored choice is dropped.
      merge: (persisted, current) => ({ ...current, ...(persisted as Partial<AppState>), visualPref: "auto" }),
      partialize: (s) => ({
        sessionToken: s.sessionToken,
        authKind: s.authKind,
        demoMode: s.demoMode,
        lastSearchId: s.lastSearchId,
        companion: s.companion,
        backdropSeen: s.backdropSeen,
        backdropSitesSeen: s.backdropSitesSeen,
        destination: s.destination,
      }),
    },
  ),
);
