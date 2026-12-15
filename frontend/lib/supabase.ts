"use client";
import type { SupabaseClient } from "@supabase/supabase-js";
import { SUPABASE_ANON_KEY, SUPABASE_URL } from "./constants";

/** D-001: anonymous Supabase sign-in when configured; publishable anon key only.
 * The SDK (~250 KB unminified) is imported on first use only (D-025), so pages never download it when Supabase
 * auth is not configured, and configured sessions load it once, in parallel with the first API call. */
let client: Promise<SupabaseClient> | null = null;

export function supabaseEnabled(): boolean {
  return Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);
}

export function getSupabase(): Promise<SupabaseClient> | null {
  if (!supabaseEnabled()) return null;
  client ??= import("@supabase/supabase-js").then(({ createClient }) =>
    createClient(SUPABASE_URL, SUPABASE_ANON_KEY, { auth: { persistSession: true, autoRefreshToken: true } }),
  );
  return client;
}

export async function supabaseAccessToken(): Promise<string | null> {
  const pending = getSupabase();
  if (!pending) return null;
  const sb = await pending;
  const { data } = await sb.auth.getSession();
  if (data.session) return data.session.access_token;
  const { data: signed, error } = await sb.auth.signInAnonymously();
  if (error) return null;
  return signed.session?.access_token ?? null;
}
