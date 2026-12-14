import { describe, expect, it } from "vitest";
import {
  canSubmitDestination,
  describeDelivery,
  describeDestinationState,
  describeUrl,
  eventLabel,
  kindLabel,
  slackUrlProblem
} from "../src/integrations";

describe("integration destinations", () => {
  it("names the kind in words a person chose, not in the words of the API", () => {
    expect(kindLabel("slack")).toBe("Slack channel");
    expect(kindLabel("signed")).toBe("Signed webhook");
  });

  it("shows only the host of a webhook URL, because the rest of it is a credential", () => {
    expect(describeUrl("https://hooks.slack.com/services/T000/B000/secretpart")).toBe("hooks.slack.com");
    expect(describeUrl("not a url")).toBe("an address that is not a URL");
  });

  it("says a dead destination is dead and what to do about it", () => {
    const dead = describeDestinationState({ active: false, kind: "slack" });
    expect(dead).toMatch(/Turned off after repeated failures/);
    expect(dead).toMatch(/recreate the webhook in Slack/);
    expect(describeDestinationState({ active: true, kind: "slack" })).toBe("Posting to this channel.");
    expect(describeDestinationState({ active: true, kind: "signed" })).toBe("Delivering signed requests.");
  });

  it("describes a delivery by what happened rather than by its status code", () => {
    expect(describeDelivery({ status: "delivered", attempts: 1, last_error: null })).toBe("delivered on the first try");
    expect(describeDelivery({ status: "delivered", attempts: 3, last_error: null })).toBe("delivered on attempt 3");
    expect(describeDelivery({ status: "pending", attempts: 2, last_error: "HTTP 503" })).toBe(
      "waiting to retry, 2 attempts so far"
    );
    expect(describeDelivery({ status: "failed", attempts: 1, last_error: "HTTP 404" })).toBe(
      "gave up after 1 attempt (HTTP 404)"
    );
  });

  it("refuses a Slack destination pointed at a non-Slack URL before the request is sent", () => {
    expect(slackUrlProblem("https://hooks.slack.com/services/T/B/x")).toBeNull();
    expect(slackUrlProblem("http://localhost:9999/slack")).toBeNull();
    const problem = slackUrlProblem("https://example.com/hooks");
    expect(problem).toMatch(/hooks\.slack\.com/);
    expect(slackUrlProblem("")).toMatch(/Paste the webhook URL/);
  });

  it("will not submit a destination with no events, because it would never fire", () => {
    expect(canSubmitDestination("slack", "https://hooks.slack.com/services/T/B/x", [])).toBe(false);
    expect(canSubmitDestination("slack", "https://hooks.slack.com/services/T/B/x", ["task.created"])).toBe(true);
    expect(canSubmitDestination("signed", "https://example.com/h", ["task.created"])).toBe(true);
    expect(canSubmitDestination("signed", "short", ["task.created"])).toBe(false);
  });

  it("translates an event id into the sentence a person needs to choose it", () => {
    expect(eventLabel("task.completed")).toBe("A task is completed");
    expect(eventLabel("something.new")).toBe("something.new");
  });
});
