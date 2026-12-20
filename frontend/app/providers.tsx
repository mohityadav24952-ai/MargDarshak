"use client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { MotionConfig } from "motion/react";
import { useAppStore } from "@/lib/store";
import { ApiError } from "@/lib/api/client";

export function Providers({ children }: { children: React.ReactNode }) {
  const [qc] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: (n, e) => !(e instanceof ApiError && e.status < 500) && n < 2,
            refetchOnWindowFocus: false,
            // D-041: data younger than 15 s is reused when a page mounts again; polling and invalidation still refetch.
            staleTime: 15_000,
          },
        },
      }),
  );
  const still = useStillMotion();
  return (
    <QueryClientProvider client={qc}>
      <MotionConfig reducedMotion={still ? "always" : "user"}>{children}</MotionConfig>
    </QueryClientProvider>
  );
}

/** Motion is off when the user chose "Still" or the browser asks to save data; the OS reduced-motion setting is
 * honoured separately by MotionConfig("user") and the CSS media query. Mirrored on <html data-motion>. */
function useStillMotion() {
  const pref = useAppStore((s) => s.visualPref);
  const [saveData, setSaveData] = useState(false);
  useEffect(() => {
    const c = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
    setSaveData(Boolean(c?.saveData));
  }, []);
  const still = pref === "still" || saveData;
  useEffect(() => {
    document.documentElement.dataset.motion = still ? "still" : "auto";
  }, [still]);
  return still;
}
