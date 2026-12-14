# TeamOS product requirements

Status of this document: written from the running code on 13 December 2026, not from the
original PRD. Where the product does less than the PRD claims, the table says so.

## Target users

Small engineering teams of two to eight who research in the browser. The person who benefits is the
one who keeps losing context when a tab closes, a teammate's research never reaches them, or the
sprint checklist lives somewhere other than the work.

## Problems, in the order they hurt

1. Research dies with the tab. A page someone found at 11am is gone by the afternoon.
2. Nobody can see what a teammate is actually reading, so duplicate work is invisible.
3. Highlights and documents arrive in chat and are never findable again.
4. The sprint checklist and the work live in different places, so progress is a guess.

## Primary workflows

| Workflow | Entry point | What happens | Status |
| --- | --- | --- | --- |
| Share the page you are on | Right-click, "Share entire page to Team" | Screenshot captured, summary generated, item appears in the workspace feed, event broadcast | Implemented |
| Share a highlight | Right-click, "Share selected text to Team" | Selection text stored as a highlight, appears in the feed | Implemented |
| Share a note or link from the panel | Feed tab composer | Duplicate check runs, item created, feed refetches | Implemented |
| See who is reading what | Team tab | Presence cards with status and current activity, updated by the background worker | Implemented |
| Track the sprint | Tasks tab | Checklists roll up to task progress, then to sprint and per-member progress | Implemented |
| Search what the team saved | Search tab | Substring search across title, summary, url and type in the workspace | Implemented |
| Ask an agent to research | AI Agent tab | Prompt posted, log lines streamed over the socket | Blocked: needs a model key |
| Delete something shared | Panel or API | Author or workspace admin deletes it, its screenshot file goes with it | Implemented |

## Existing capabilities

- Chrome side panel, eight tabs, Manifest V3 build through Plasmo.
- Bearer-token authentication with workspace membership and roles (owner, admin, member).
- Workspace isolation on every route, proven by test.
- WebSocket room per workspace, token-verified, reconnecting with backoff.
- Screenshot storage on disk with signed, workspace-bound delivery and a seven day retention sweep.
- FastAPI backend with 18 routes, Pydantic v2 validation, security headers.
- 58 backend tests, 26 landing page tests.

## Missing capabilities

| Gap | Consequence |
| --- | --- |
| Persistent database | A restart wipes the workspace. `infra/docker/docker-compose.yml` defines Postgres and Redis but nothing uses them |
| Supabase sign-in in the panel | The backend can verify Supabase tokens, but the panel cannot obtain one yet, so a real deployment has no way to sign in |
| Offline share queue | A share attempted while the backend is down is lost |
| Real vector store | Duplicate detection and the graph use an in-process cosine index over word counts |
| AI engine key | The research agent cannot run |
| Chrome Web Store listing | Install is unpacked only |
| Rate limiting | Nothing stops a token holder from hammering the API |

## Proposed features, ranked

P0 (in this pass): authentication, workspace isolation, secure session handling, attachment storage
with retention. P1: Postgres persistence, Supabase sign-in in the panel, offline queue, audit log of
membership and deletion events. P2: real embeddings, notification centre, per-workspace invite
management UI. See ROADMAP.md for the dated view.

## API requirements

- Every workspace route requires `Authorization: Bearer <token>`; a missing or invalid token is 401.
- The workspace is selected with `X-Workspace-Id` (or `?ws=`); non-membership is 403 whether or not
  the workspace exists, so ids cannot be probed.
- Mutations that touch another member's record require the admin or owner role.
- The WebSocket takes the token as a query parameter and refuses connections for workspaces the
  caller is not in.
- Attachments are served only through signed URLs bound to the owning workspace.

## Database requirements

Current: in-process `MemoryStore` with `workspace_id` on every entity and a `memberships` map.
Required for production: Postgres tables for workspaces, memberships, members, tasks, contexts,
notifications, attachments; row level security keyed on the JWT subject; migrations under Alembic
(already a dependency, no migrations written yet).

## Security and privacy requirements

- Tokens are never bundled in the extension; they are obtained at runtime and held in memory plus
  `chrome.storage.local`.
- The browser extension must not collect page content it was not asked to share. Today the
  background worker sends only the active tab's title and URL for presence, and a share sends only
  the page the user acted on.
- Attachments expire after seven days and are deleted when the share is deleted.
- No secret is returned by any endpoint; `/auth/config` reports the mode only.

## Deployment requirements

- Static landing page on Vercel, root `landing`, push to `main` deploys.
- Backend needs HTTPS, a Postgres instance and a Supabase project before it can be public.
- The extension needs a store listing or a signed release before install is one click.

## Product acceptance criteria

1. A user with no token cannot read any workspace data (401).
2. A member of workspace A cannot read, search or delete anything in workspace B (403), proven by test.
3. A member cannot change another member's presence (403); an owner can.
4. A shared screenshot is stored outside the record, served by signed URL, and removed on delete and
   on retention expiry, proven by test.
5. The panel cannot load workspace data without a session, and says so when it has none.
6. Every screenshot on the landing page comes from the built extension.

## Task due dates, 14 December 2026

A task can carry a due date, and the panel says which date in the words people scan for:
"Due today", "Due tomorrow", "Due Dec 17", and for a date that has passed, "Was due Dec 12"
in a red pill. Overdue is computed by the backend from the date and the status, never stored,
so it cannot go stale or disagree between two clients.

The date is a plain ISO date, not a timestamp. "Due Thursday" means the whole of Thursday in
the reader's own timezone, and a timestamp would silently pick one for them. A date that is
not a real calendar day, such as 2027-02-30, is refused rather than accepted for its shape.
An empty value clears the date, which is different from "due today" and different from "no
date set" being read as overdue.

The first layout of the create row overflowed a 430px panel: the title input, the date input
and the button on one line pushed the button off the edge and produced a horizontal scrollbar.
It is now two rows, verified by screenshot at 430 and 360.

## Comments and activity history, 14 December 2026

A task expands to show its checklist, its comments and a box to add one. Comments are listed
oldest first with their author, so the discussion reads in the order it happened. Any member of
the workspace can comment; only the author or an admin can delete one. A comment is refused if it
is empty or over 2000 characters, and a comment on a task in another workspace answers 404 rather
than confirming the task exists.

The activity feed at `/activity/` is the workspace's history: comments, deletions, invitations
accepted, memberships created. Any member can read it, because knowing what happened in your own
workspace is the point of an activity feed. The audit log at `/audit/` stays admin-only because it
carries roles and permission-shaped detail.

Both were verified in the real extension: the comment was typed into the panel, posted through the
UI, and the backend logged `POST /task/task-1/comments`; the panel then showed "1 comment", the
author and the text. Screenshots at 430 and 360.

## Notifications and duplicate explanations, 14 December 2026

The Home tab now lists notifications, unread first, with a Mark read action. Before this the
backend created them and nothing in the product ever showed one: a duplicate flag, an AI summary
notice and a task assignment all landed in the database and in nobody's field of view.

A duplicate is explained rather than announced. The card says which item it matched, how similar
it is and who shared that item, then states the limit in the same breath: a similarity check at
the 80% threshold, not a verdict, and two different pages can match on a shared template. The
score is read whether the API sends a fraction or a percentage, and if no score is present the
card does not invent one.

Verified in the real extension by sharing the same page twice through the API and reloading the
panel: the second share produced "Possible duplicate: This looks 100% similar to TeamOS pricing
page, shared by user-1" with the caveat underneath. Screenshot at 430.

## Per-resource permissions on shared items, 14 December 2026

A shared item is workspace-visible by default, which is what sharing with your team means. The
author can make it private: visible to them and to workspace admins, and to nobody else. The feed
and the search both honour it, so a private item is not findable by a member who cannot see it,
and the panel shows a "Private" pill with a control to change it for the author only.

The default is deliberately the existing behaviour. A permission feature that quietly narrows
what people already shared would be worse than no feature, and a reader who finds a missing value
gets "private" rather than "workspace": the failure mode of an unrecorded visibility should be
that nothing leaks.

Verified in the real extension: two items shared, one made private from the Feed tab, the pill and
the notice appearing, and the backend logging the PATCH. Screenshot at 430.

## Extension onboarding, 14 December 2026

A first run used to open on a dashboard of numbers with no explanation of what any of it was for,
which is the state in which someone closes a tool and does not come back. The Home tab now opens
with three steps in the order that makes the product make sense: keep the panel open, share what you
are reading, bring a teammate in. Each says what to do and where.

Dismissing it writes a single flag to `chrome.storage.local` and the card does not return, including
across reloads. Only an explicit `true` counts as dismissed: a string "true" or an unrelated key
shows the card again, so a storage mishap errs towards explaining rather than towards silence.

Verified in the real extension: a fresh profile shows the card, "Got it" stores the flag, and a
reload after that shows the dashboard without it.

## Workspace settings, 14 December 2026

An owner or admin can rename the workspace from the Team tab, with a Save that reports "Saved" or
the server's refusal. A plain member does not see the block at all rather than seeing it and being
refused, and the API refuses them independently of what the panel shows.

Two defects were found while wiring it, both the same shape as the presence one: the Team tab
identified "you" as a fixed `user-1`, so a signed-in account would see someone else's presence as
its own and send its focus-mode changes as that id; and a newly created task was assigned to
`user-1` regardless of who created it. Both now read the signed-in account from the stored session.

## Saved collections, 14 December 2026

Any member can save a shared item to their own collection, named or unsorted, and see their
collections at the top of the Feed with a star on each row that reflects whether it is saved. A
collection is private to the person who made it: another member's saves are not visible, and saving
an item you cannot see is refused rather than silently granting you a way to read it.

Re-saving an item with a different name moves it between collections instead of creating a second
copy, and an unlabelled save lands in "Unsorted". Verified through the UI: a collection named "Q1
research", an item starred, the star flipping to ★ Saved, the collection listed with its count and a
Remove action, and the backend logging the POST. Screenshot at 430.

## API keys, 14 December 2026

The Team tab has an API keys block for an owner or an admin. Creating a key requires a name and at
least one scope, with neither scope preselected: the button stays disabled until both exist, because
a default is how every key ends up with write access. Each scope is described by its consequence
rather than its name, "can read everything in this workspace" and "can change and delete everything
in this workspace", since read and write describe the mechanism and not what a person is agreeing to.

The secret is shown once, in a block that says so, and cannot be read back afterwards: the list shows
only the key's name, its eight-character prefix, its scopes, and when it was last used. Last used is a
sentence rather than a timestamp, and a key that has never been used or has been idle for thirty days
is marked in amber as worth revoking, with the revoke control beside it.

Revoking takes two steps, and the second names the key, its scopes and what stops working: "Scripts
using Q1 dashboard (read) will start failing immediately. You can mint a replacement in this panel,
but the old key will not work again." It does not ask you to type the name. Typed confirmation belongs
to actions that destroy something unrecoverable; revoking a key breaks a caller that the owner can
replace in the same panel, and making that expensive teaches people to leave keys alive forever.

Verified in the real extension: the create button was disabled with no name, still disabled with a
name and no scope, enabled once a scope was ticked, the key was created and the backend logged the
POST, and the list showed the prefix, the consequence sentence and the never-used warning. The secret
block was confirmed present in the rendered DOM by matching its `tk_` form; the screenshot does not
reach it because the panel scrolls below the fold.
