/**
 * Cold-start handling for a backend on a free host.
 *
 * A free Render web service spins down after 15 minutes without inbound traffic
 * and takes roughly a minute to wake. Nothing here keeps it warm on purpose: the
 * workspace shares 750 free instance-hours a month, so one service held warm
 * around the clock would consume 720 of them and risk suspending the others.
 *
 * The panel therefore waits out loud. It says what is probably happening, how
 * long it has been waiting and how many attempts it has made, and it never shows
 * progress it cannot justify.
 */
export const COLD_START_HINT =
  "The TeamOS backend is not answering. If it runs on a free Render instance, it sleeps after 15 minutes without traffic and takes about a minute to wake. It is not kept warm on purpose: the workspace shares 750 free instance-hours a month, and one service held warm around the clock would exhaust the shared allowance.";

export const MAX_RETRY_DELAY_MS = 30_000;
export const BASE_RETRY_DELAY_MS = 2_000;

/** 2s, 4s, 8s, 16s, then 30s for every attempt after that. */
export function retryDelayMs(attempt: number): number {
  const safeAttempt = Math.max(1, Math.floor(attempt));
  return Math.min(MAX_RETRY_DELAY_MS, BASE_RETRY_DELAY_MS * 2 ** (safeAttempt - 1));
}

export interface ColdStartStatus {
  attempt: number;
  elapsedSeconds: number;
  nextRetrySeconds: number;
  label: string;
  detail: string;
}

/** Text for the waiting state. Describes the wait, never a result. */
export function coldStartStatus(attempt: number, elapsedMs: number): ColdStartStatus {
  const safeAttempt = Math.max(1, Math.floor(attempt));
  const elapsedSeconds = Math.max(0, Math.round(elapsedMs / 1000));
  const nextRetrySeconds = Math.round(retryDelayMs(safeAttempt) / 1000);
  return {
    attempt: safeAttempt,
    elapsedSeconds,
    nextRetrySeconds,
    label: `Waiting for the backend, attempt ${safeAttempt}`,
    detail:
      `Waited ${elapsedSeconds}s so far. Retrying in ${nextRetrySeconds}s. ` +
      "A sleeping free instance usually takes about a minute to answer.",
  };
}
