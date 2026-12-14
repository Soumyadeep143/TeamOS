/**
 * How an integration destination is described to the person who set it up.
 *
 * The failure this file exists to prevent: a destination that stopped delivering looks exactly like
 * one that was never configured, and a person who set it up in March will not go looking. So the
 * state is always a sentence, and a dead one says what killed it and what to do next.
 */
import type { WebhookDeliverySummary, WebhookEndpointSummary, WebhookKind } from "@teamos/types";

export const WEBHOOK_EVENTS: { id: string; label: string }[] = [
  { id: "task.created", label: "A task is created" },
  { id: "task.completed", label: "A task is completed" },
  { id: "comment.created", label: "Someone comments on a task" },
  { id: "context.shared", label: "Someone shares a page or highlight" },
  { id: "context.deleted", label: "A shared item is removed" },
  { id: "invite.accepted", label: "Someone joins the workspace" },
  { id: "workspace.updated", label: "Workspace settings change" }
];

export function kindLabel(kind: WebhookKind): string {
  return kind === "slack" ? "Slack channel" : "Signed webhook";
}

export function eventLabel(id: string): string {
  return WEBHOOK_EVENTS.find((event) => event.id === id)?.label ?? id;
}

/** The host alone: the rest of a webhook URL is a credential and does not belong on screen. */
export function describeUrl(url: string): string {
  try {
    return new URL(url).host;
  } catch {
    return "an address that is not a URL";
  }
}

export function describeDestinationState(endpoint: Pick<WebhookEndpointSummary, "active" | "kind">): string {
  if (endpoint.active) {
    return endpoint.kind === "slack" ? "Posting to this channel." : "Delivering signed requests.";
  }
  return endpoint.kind === "slack"
    ? "Turned off after repeated failures. Nothing has been posted since, and turning it back on will not fix a revoked URL: recreate the webhook in Slack and add it again."
    : "Turned off after repeated failures. Nothing has been delivered since. Fix the receiving end, then turn it back on.";
}

export function describeDelivery(delivery: Pick<WebhookDeliverySummary, "status" | "attempts" | "last_error">): string {
  if (delivery.status === "delivered") {
    return delivery.attempts <= 1 ? "delivered on the first try" : `delivered on attempt ${delivery.attempts}`;
  }
  if (delivery.status === "pending") {
    return `waiting to retry, ${delivery.attempts} attempt${delivery.attempts === 1 ? "" : "s"} so far`;
  }
  const reason = delivery.last_error ? ` (${delivery.last_error})` : "";
  return `gave up after ${delivery.attempts} attempt${delivery.attempts === 1 ? "" : "s"}${reason}`;
}

/** Whether a Slack destination can be saved with this URL, said before the request rather than after. */
export function slackUrlProblem(url: string): string | null {
  const trimmed = url.trim();
  if (!trimmed) return "Paste the webhook URL Slack gave you.";
  if (/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?\//.test(trimmed)) return null;
  if (trimmed.startsWith("https://hooks.slack.com/")) return null;
  return "A Slack destination needs a Slack incoming webhook URL, which starts with https://hooks.slack.com/. A general webhook URL is a signed webhook instead.";
}

export function canSubmitDestination(kind: WebhookKind, url: string, events: string[]): boolean {
  if (events.length === 0) return false;
  if (kind === "slack") return slackUrlProblem(url) === null;
  return url.trim().length >= 8;
}
