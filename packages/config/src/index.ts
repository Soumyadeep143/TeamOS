/**
 * Build-time configuration for the extension.
 *
 * Plasmo only inlines variables prefixed `PLASMO_PUBLIC_` into the bundle. A bare
 * `process.env.SUPABASE_URL` is compiled to `undefined`, so a build could never carry
 * Supabase settings and sign-in reported "not configured" no matter what the build
 * environment held. The `PLASMO_PUBLIC_` names are therefore the ones a build uses;
 * the unprefixed names stay as a fallback so the test suite and a plain Node run still
 * work.
 */
// The extension has no Node types and no @types/node dependency, so `process` is
// declared here with just what this module uses. esbuild replaces the
// `process.env.PLASMO_PUBLIC_*` references textually at build time, so this
// declaration never reaches the bundle.
declare const process: { env: Record<string, string | undefined> };

const env: Record<string, string | undefined> = process.env ?? {};

export const API_BASE_URL =
  process.env.PLASMO_PUBLIC_API_BASE_URL ?? env.API_BASE_URL ?? "http://localhost:8000";
export const WS_BASE_URL =
  process.env.PLASMO_PUBLIC_WS_BASE_URL ?? env.WS_BASE_URL ?? API_BASE_URL.replace(/^http/, "ws");

/**
 * Supabase project, used only for the panel's sign-in flow. The client key is a
 * public key by design (it is safe in a browser bundle); the project URL and the
 * key are read at build time, so a build without them simply reports that sign-in
 * is not configured instead of shipping a broken button.
 *
 * The key is passed to Supabase as the `apikey` header and is never parsed here, so
 * either form works: a newer project's publishable key (`sb_publishable_...`, not a
 * JWT) or a legacy anon key (a JWT). The publishable names win when both are set.
 */
export const SUPABASE_URL =
  process.env.PLASMO_PUBLIC_SUPABASE_URL ?? env.SUPABASE_URL ?? "";
export const SUPABASE_ANON_KEY =
  process.env.PLASMO_PUBLIC_SUPABASE_PUBLISHABLE_KEY ??
  process.env.PLASMO_PUBLIC_SUPABASE_ANON_KEY ??
  env.SUPABASE_PUBLISHABLE_KEY ??
  env.SUPABASE_ANON_KEY ??
  "";
export const SUPABASE_CONFIGURED = Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);
