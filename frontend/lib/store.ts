"use client";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

type AuthKind = "token" | "supabase";

interface AppState {
  sessionToken: string | null;
  authKind: AuthKind | null;
  demoMode: boolean;
  lastSearchId: string | null;
  backendAwake: boolean;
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
      setSession: (token, kind, demoMode) => set({ sessionToken: token, authKind: kind, demoMode }),
      clearSession: () => set({ sessionToken: null, authKind: null }),
      setDemoMode: (v) => set({ demoMode: v }),
      setLastSearchId: (id) => set({ lastSearchId: id }),
      setBackendAwake: (v) => set({ backendAwake: v }),
    }),
    {
      name: "margdarshak",
      storage: safeStorage,
      partialize: (s) => ({ sessionToken: s.sessionToken, authKind: s.authKind, demoMode: s.demoMode, lastSearchId: s.lastSearchId }),
    },
  ),
);
