"use client";
/** Opt-in device location (D-027; called "Device location" in the UI since D-031). Browser Geolocation API
 * only: watchPosition for changes plus a 45 s fresh-fix request while visible. No WebSocket and no request
 * of any kind carries it. Starts only when the traveller presses the button; the browser asks for
 * permission. The position lives in this hook's state only: it is never stored, logged, put in a URL, sent to
 * the backend or to any model. Watching stops when the traveller stops it, when the component unmounts (they
 * leave the journey page) or when permission is revoked. */
import { useCallback, useEffect, useRef, useState } from "react";
import type { Fix } from "@/lib/tracking";

export type PhoneStatus = "off" | "asking" | "on" | "denied" | "unsupported" | "error";
export type PhoneLocation = { status: PhoneStatus; fix: Fix | null; message: string | null };

const OPTIONS: PositionOptions = { enableHighAccuracy: true, maximumAge: 15_000, timeout: 30_000 };
/** watchPosition reports only when the position changes, so a device standing still (a laptop, a phone on a
 * table, a train halted at a station) gets no new callback and its fix looked stale after 2 min (STALE_MS).
 * While sharing, ask for a fresh fix this often, and whenever the page becomes visible again (D-031). */
export const REFRESH_MS = 45_000;
const REFRESH_OPTIONS: PositionOptions = { enableHighAccuracy: true, maximumAge: 0, timeout: 20_000 };

export function usePhoneLocation() {
  const [state, setState] = useState<PhoneLocation>({ status: "off", fix: null, message: null });
  const watch = useRef<number | null>(null);
  const refresh = useRef<ReturnType<typeof setInterval> | null>(null);
  const onVisible = useRef<(() => void) | null>(null);
  const perm = useRef<PermissionStatus | null>(null);

  const clear = useCallback(() => {
    if (watch.current !== null && typeof navigator !== "undefined" && navigator.geolocation) {
      navigator.geolocation.clearWatch(watch.current);
    }
    watch.current = null;
    if (refresh.current !== null) clearInterval(refresh.current);
    refresh.current = null;
    if (onVisible.current) document.removeEventListener("visibilitychange", onVisible.current);
    onVisible.current = null;
    if (perm.current) perm.current.onchange = null;
    perm.current = null;
  }, []);

  const stop = useCallback(() => {
    clear();
    setState({ status: "off", fix: null, message: null });
  }, [clear]);

  const start = useCallback(() => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setState({ status: "unsupported", fix: null, message: "This browser cannot share your location." });
      return;
    }
    clear();
    setState((s) => ({ status: "asking", fix: s.fix, message: null }));
    const onFix = (p: GeolocationPosition) =>
      setState({
        status: "on",
        message: null,
        fix: { lat: p.coords.latitude, lon: p.coords.longitude, accuracyM: p.coords.accuracy, at: p.timestamp },
      });
    const poll = () => {
      if (document.visibilityState !== "visible") return; // browsers pause location in background tabs anyway
      navigator.geolocation.getCurrentPosition(onFix, () => undefined, REFRESH_OPTIONS);
    };
    refresh.current = setInterval(poll, REFRESH_MS);
    onVisible.current = poll;
    document.addEventListener("visibilitychange", poll);
    watch.current = navigator.geolocation.watchPosition(
      onFix,
      (e) => {
        if (e.code === e.PERMISSION_DENIED) {
          clear();
          setState({
            status: "denied",
            fix: null,
            message: "Location permission is blocked for this site. Allow it in your browser's site settings, then try again.",
          });
          return;
        }
        // Unavailable or timed out: keep watching; show why while there is no fix yet.
        setState((s) => ({
          status: s.fix ? "on" : "error",
          fix: s.fix,
          message:
            e.code === e.TIMEOUT
              ? "Getting a location fix is taking long. Keep the page open; it keeps trying."
              : "Your device could not get a location fix. Move near a window or check that location is on.",
        }));
      },
      OPTIONS,
    );
    // Revoking permission in the browser stops tracking at once.
    navigator.permissions
      ?.query({ name: "geolocation" as PermissionName })
      .then((p) => {
        perm.current = p;
        p.onchange = () => {
          if (p.state === "denied") {
            clear();
            setState({ status: "denied", fix: null, message: "Location permission was turned off, so sharing stopped." });
          }
        };
      })
      .catch(() => undefined);
  }, [clear]);

  useEffect(() => clear, [clear]);

  return { ...state, start, stop };
}
