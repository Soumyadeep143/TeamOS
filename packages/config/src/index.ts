export const API_BASE_URL = process.env.API_BASE_URL ?? "http://localhost:8000";
export const WS_BASE_URL = process.env.WS_BASE_URL ?? API_BASE_URL.replace(/^http/, "ws");

/**
 * Supabase project, used only for the panel's sign-in flow. The anon key is a
 * public client key by design (it is safe in a browser bundle); the project URL
 * and the key are read at build time, so a build without them simply reports
 * that sign-in is not configured instead of shipping a broken button.
 */
export const SUPABASE_URL = process.env.SUPABASE_URL ?? "";
export const SUPABASE_ANON_KEY = process.env.SUPABASE_ANON_KEY ?? "";
export const SUPABASE_CONFIGURED = Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);
