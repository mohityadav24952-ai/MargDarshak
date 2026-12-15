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
    if (e.code === "SAGA_ACTIVE" || e.code === "LEG_NOT_BOOKABLE")
      return { title: "Already in progress.", action: "Wait for the current step to finish.", requestId: e.requestId };
    return { title: e.message, action: "Try again; if it keeps failing, note the request ID.", requestId: e.requestId };
  }
  return { title: "Could not reach the server.", action: "Check your connection and retry.", requestId: null };
}
