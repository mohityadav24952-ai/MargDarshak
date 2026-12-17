"use client";
/** All HTTP from the browser (§8.4). Adds X-Session-Token / Supabase bearer and Idempotency-Key,
 * maps 401 → session re-creation, network/502/503 → WakeGate, errors → ApiError with request ID. Requests wait
 * for the backend and a session (ready.ts) instead of the whole page waiting. */
import createClient, { type Middleware } from "openapi-fetch";
import type { paths } from "./schema";
import { API_BASE_URL } from "../constants";
import { newIdempotencyKey } from "../idempotency";
import { useAppStore } from "../store";
import { supabaseAccessToken, supabaseEnabled } from "../supabase";
import { whenApiReady } from "./ready";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public requestId: string | null,
    public details: Record<string, unknown> = {},
    public retryAfter: number | null = null,
  ) {
    super(message);
  }
}

const MUTATING = new Set(["POST", "PUT", "PATCH", "DELETE"]);

const authMiddleware: Middleware = {
  async onRequest({ request }) {
    await whenApiReady(request.method, request.url);
    const { sessionToken, authKind } = useAppStore.getState();
    if (authKind === "supabase" && supabaseEnabled()) {
      const jwt = await supabaseAccessToken();
      if (jwt) request.headers.set("Authorization", `Bearer ${jwt}`);
    } else if (sessionToken) {
      request.headers.set("X-Session-Token", sessionToken);
    }
    if (MUTATING.has(request.method) && !request.headers.has("Idempotency-Key")) {
      request.headers.set("Idempotency-Key", newIdempotencyKey());
    }
    return request;
  },
  async onResponse({ response }) {
    if (response.status === 401) {
      useAppStore.getState().clearSession();
    }
    if (response.status === 502 || response.status === 503) {
      useAppStore.getState().setBackendAwake(false);
    }
    return response;
  },
  onError() {
    useAppStore.getState().setBackendAwake(false);
  },
};

export const api = createClient<paths>({ baseUrl: API_BASE_URL });
api.use(authMiddleware);

type ErrorBody = { error?: { code?: string; message?: string; details?: Record<string, unknown>; request_id?: string } };

/** Unwrap an openapi-fetch result or throw ApiError. */
export async function unwrap<T>(p: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  const { data, error, response } = await p;
  if (error !== undefined || !response.ok) {
    const body = (error ?? {}) as ErrorBody;
    const ra = response.headers.get("Retry-After");
    throw new ApiError(
      response.status,
      body.error?.code ?? `HTTP_${response.status}`,
      body.error?.message ?? "Request failed.",
      body.error?.request_id ?? response.headers.get("X-Request-ID"),
      body.error?.details ?? {},
      ra ? Number(ra) : null,
    );
  }
  return data as T;
}

export function friendlyError(e: unknown): { title: string; action: string; requestId: string | null } {
  if (e instanceof ApiError) {
    if (e.status === 429)
      return { title: "Too many requests right now.", action: `Please retry in ${e.retryAfter ?? 10} seconds.`, requestId: e.requestId };
    // Each conflict says what actually happened (D-030): "add travellers first" or "this leg is already with the
    // supplier" used to read "Already in progress.", which looked like a stuck lock.
    if (e.code === "SAGA_ACTIVE")
      return { title: "Another booking step is still running for this trip.", action: "Wait a few seconds; this page updates by itself when it finishes.", requestId: e.requestId };
    if (e.code === "LEG_NOT_BOOKABLE" && e.details.reason === "TRAVELLERS_REQUIRED")
      return { title: "Traveller details are needed first.", action: "Save every traveller in step 1, then book again.", requestId: e.requestId };
    if (e.code === "LEG_NOT_BOOKABLE" && e.details.status === "CONFIRMED")
      return { title: "This leg is already booked.", action: "Nothing more to do; its reference is shown on the leg.", requestId: e.requestId };
    if (e.code === "LEG_NOT_BOOKABLE" && typeof e.details.status === "string")
      return { title: `This leg cannot be booked right now (it is ${e.details.status.toLowerCase().replaceAll("_", " ")}).`, action: "The page has been refreshed; use the action shown on the leg.", requestId: e.requestId };
    if (e.code === "LEG_NOT_BOOKABLE")
      return { title: e.message, action: "The page has been refreshed; use the action shown on the leg.", requestId: e.requestId };
    if (e.code === "VALIDATION_ERROR" && !e.details.fields)
      return { title: e.message, action: "Correct it and try again.", requestId: e.requestId };
    return { title: e.message, action: "Try again; if it keeps failing, note the request ID.", requestId: e.requestId };
  }
  return { title: "Could not reach the server.", action: "Check your connection and retry.", requestId: null };
}
