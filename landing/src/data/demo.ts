import type { ContextItem, Member, Task } from "../lib/types";

/**
 * Sample workspace used by the on-page demonstration. The shapes match the
 * backend's Pydantic schemas (workspace, member, context, task) so the demo
 * exercises the same logic the extension talks to over REST.
 */
export const MEMBERS: Member[] = [
  {
    id: "user-1",
    name: "Soumyadeep",
    initials: "SS",
    role: "Founder",
    status: "online",
    activity: "Researching browser agents"
  },
  {
    id: "user-2",
    name: "John Doe",
    initials: "JD",
    role: "Engineer",
    status: "busy",
    activity: "Reviewing the Q3 teardown"
  },
  {
    id: "user-3",
    name: "Priya Nair",
    initials: "PN",
    role: "Design",
    status: "idle",
    activity: "Idle for 12m"
  }
];

const MINUTE = 60_000;

export const SEED_CONTEXTS: ContextItem[] = [
  {
    id: "ctx-browser-use",
    type: "page",
    title: "Browser Use competitor analysis",
    url: "https://github.com/browser-use/browser-use",
    summary: "GitHub repository for the Browser Use agent framework.",
    authorId: "user-1",
    createdAt: 42 * MINUTE,
    mentions: 1,
    contributors: ["user-1"]
  },
  {
    id: "ctx-stripe",
    type: "highlight",
    title: "Stripe: usage-based billing docs",
    url: "https://docs.stripe.com/billing/subscriptions/usage-based",
    summary: "Meter events are aggregated into billing meters before they become invoice line items.",
    authorId: "user-2",
    createdAt: 26 * MINUTE,
    mentions: 1,
    contributors: ["user-2"]
  },
  {
    id: "ctx-teardown",
    type: "document",
    title: "Competitive teardown: browser agents Q3.pdf",
    summary:
      "Comparison of browser automation agents across context retention, presence and audit trail. None of the tools tested keeps a shared team context feed.",
    authorId: "user-2",
    createdAt: 14 * MINUTE,
    mentions: 1,
    contributors: ["user-2"]
  },
  {
    id: "ctx-anthropic",
    type: "page",
    title: "Anthropic: effective context engineering",
    url: "https://www.anthropic.com/engineering/effective-context-engineering",
    summary:
      "Compaction, sub-agent boundaries and just-in-time retrieval for long-running agents. Teams that externalise context recover faster from handoffs.",
    authorId: "user-3",
    createdAt: 6 * MINUTE,
    mentions: 1,
    contributors: ["user-3"]
  }
];

export const SEED_TASKS: Task[] = [
  {
    id: "task-feed-v2",
    title: "Ship the context feed v2",
    assignee: "user-1",
    checklist: [
      { title: "Schema for highlights", completed: true },
      { title: "Websocket fan-out", completed: true },
      { title: "Duplicate detection threshold", completed: false }
    ]
  },
  {
    id: "task-presence",
    title: "Audit presence privacy",
    assignee: "user-2",
    checklist: [
      { title: "Define what is broadcast", completed: true },
      { title: "Opt-out per workspace", completed: true }
    ]
  },
  {
    id: "task-panel",
    title: "Side panel empty states",
    assignee: "user-3",
    checklist: [{ title: "Feed with nothing shared yet", completed: false }]
  }
];

/** Prefilled inputs so a visitor can see both branches of duplicate detection. */
export const SAMPLES = {
  duplicate:
    "Browser Use competitor analysis. GitHub repository for the Browser Use agent framework, notes on tool coverage and context retention.",
  fresh:
    "Design review moves to 4pm Thursday. Priya is bringing the density pass on the side panel; add the two tab strip screenshots from the 340px test to the deck before then.",
  link: "https://modelcontextprotocol.io/specification"
};
