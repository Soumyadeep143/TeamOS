# Roadmap

Status vocabulary, fixed: NOT STARTED, AUDITING, IMPLEMENTING, TESTING, BLOCKED, VERIFIED.

Current project status: **TESTING**. P0 is largely implemented and covered by tests, but the live
proof the directive asks for does not exist yet for two items (Supabase sign-in, offline queue), and
the backend is not deployed, so nothing here is VERIFIED.

## Sequencing change, 14 December 2026

Persistence moves from P1 onto the P0 critical path. With Supabase authentication and an
in-memory store, a real signed-in user would authenticate and then resolve to no
workspace, so "reliable authentication" could not be called working. The reasoning is the
main agent's, recorded here so the order is auditable rather than implied.

What landed: write-through persistence (`app/db/session.py`, `app/db/persistence.py`).
The in-memory store stays the API's working set and the default when
`TEAMOS_DATABASE_URL` is unset, so the test suite and a database-less deployment behave
exactly as before. Every mutation is also written to Postgres, and the store is loaded
from the database at startup, so a restart keeps the workspace instead of resetting to the
demo seed. Proven in `tests/test_persistence_postgres.py` against a real Postgres: create a
workspace, task and share through the API, clear the store, reload, and find all three;
plus a second interpreter loading the same database, which is what a restart is.

Still to do before P0-1 can be called VERIFIED:

- ~~Reads still come from the in-memory copy loaded at startup, so the API assumes one
  instance.~~ Done 14 December: reads refresh their workspace's rows from the database before
  serving, one query per read and no full reload (`persistence.refresh_tasks`,
  `refresh_contexts`, `refresh_comments`, called from the task, feed, search and comment read
  paths). The in-memory path remains the default when no database is configured. The test that
  documented the defect was written as a strict xfail, then started passing and failed on its own
  marker, which is how it was retired: `tests/test_multi_instance_reads.py`.
- ~~A first sign-in with no membership must provision a workspace.~~ Done: `app/core/auth.py`
  provisions one, on by default in supabase mode and off in local mode, with
  `TEAMOS_AUTO_PROVISION` to override either way. Tested in `tests/test_provisioning.py`.
- Sign-in, token acceptance and workspace resolution need a real account, which the
  harness in `tests/test_live_auth.py` covers the moment credentials exist.

## P0: authentication, isolation, session, storage

| # | Item | Status | Evidence or blocker |
| --- | --- | --- | --- |
| 1 | Real authentication with workspace isolation and member permissions | IMPLEMENTING | Verifier, membership checks and 20 authorisation tests are in. Supabase token verification is written but no Supabase project exists, so only the local mode has been exercised end to end. **Blocked on: a Supabase project URL (and JWT secret if the project uses HS256).** The panel sign-in form and the refresh path are written and build clean; they cannot be exercised until the project exists. |
| 2 | Secure extension-to-backend communication and session management | TESTING | Bearer token from `chrome.storage.local`, no bundled credential, `X-Workspace-Id` header, token-verified socket, CORS allowlist, security headers. Proven in a browser: 11 of 11 checks. Remaining: Supabase sign-in in the panel, and a token refresh path for long sessions. |
| 3 | Backend authorisation on every workspace operation, with a cross-workspace test | VERIFIED for the local auth mode | `tests/test_auth.py`: feed, tasks, members, search, workspace read all 403 for a non-member; two members of the same workspace can read it; broadcasts do not cross rooms. |
| 4 | Secure storage for documents and screenshots, with deletion and retention | TESTING | Disk storage at 0600, MIME allowlist, 2 MB cap, signed workspace-bound URLs, seven day sweep, delete-on-delete, 13 tests. Remaining: object storage instead of the host filesystem, and encryption at rest. |
| 5 | Synchronisation across browser sessions, graceful offline and reconnection | VERIFIED | Socket reconnects with backoff and fires `onResync`. Shares made during an outage are queued in `chrome.storage.local` and replayed oldest first, with a 4xx treated as a refusal rather than a retry. Proven in a browser: backend killed, share queued, backend restarted, queue drained, item present in the feed, queue empty (6 of 6 checks). |

## P1: make it durable and signable

| # | Item | Target |
| --- | --- | --- |
| 6 | Postgres persistence with Alembic migrations, workspace_id and RLS on every table | 15 December 2026. Schema, models and the initial migration are written and verified by applying them to a temporary database (5 tests); it needs a Postgres URL to run for real. The row level security migration is written too; a Postgres-only test skips until TEAMOS_TEST_POSTGRES_URL is set, so the policies run the moment a database exists. |
| 7 | Supabase sign-in in the side panel (supabase-js, refresh, sign-out) | 15 December 2026, once the project credentials exist. The panel, refresh path and sign-out are written; only the account is missing |
| 8 | Offline share queue with replay on reconnect | 16 December 2026 |
| 9 | Fail-closed auth default, rate limiting, audit log for membership and deletion | 17 December 2026. Landed 14 December: the fail-closed start-up guard (`app/core/config_guard.py`) and a fixed-window limiter on `/auth/dev-token` (`app/core/rate_limit.py`), 13 tests. Remaining: the audit log for membership changes and deletions. |
| 10 | Object storage for attachments with encryption at rest | 18 December 2026. Encryption at rest landed 14 December (`app/services/attachment_crypto.py`, AES-GCM, fresh nonce per file, refuses a plaintext or wrong-key file, 7 tests); production now refuses to start without `TEAMOS_STORAGE_KEY`. Remaining: object storage, which needs a bucket and a credential the owner has to create. |

## P2: product depth

| # | Item | Target |
| --- | --- | --- |
| 11 | Real embeddings behind `hydra_service`, with the interface unchanged | 22 December 2026 |
| 12 | AI engine key and a real research run end to end | Blocked on a model key |
| 13 | Side panel design system, and the eight-tab navigation fixed at 430px | 24 December 2026 |
| 14 | Chrome Web Store listing with a signed release | Needs an owner decision and a developer account |

## Fail-closed authentication, 14 December 2026

The default that needed closing: with nothing set, the service ran in local auth mode and signed
tokens with a secret written in this repository. That is the right default for a clone and the wrong
one for a deployment, and nothing distinguished the two. Anyone who read the source could mint a
token for any user id.

`TEAMOS_ENV=production` now makes the difference explicit, and in production the process refuses to
start unless the auth mode is set to something other than `local` and supabase mode has a URL (or a
legacy project secret) to verify tokens against. Refusing to start is the point: a service that boots
with forgeable credentials and logs a warning runs that way for a month.

`/auth/dev-token` is limited to twenty requests a minute per client. It is the one endpoint that mints
an identity from whatever user id the caller names, so an unbounded rate there is a way to search for
a workspace that will accept you. The limiter is per process, which is its honest scope: behind
several workers each counts separately, and it is not a defence against a distributed flood.

One more line, because the guard alone was not enough: a deployment that never set `TEAMOS_ENV` is
indistinguishable from a clone, so with the built-in secret only a loopback client is believed. Without
that rule the reasoning "the committed secret is harmless in production" would have been false for
exactly the deployment that forgot to declare itself.

## How the dates were set

The remaining P0 work is small and specific: a Supabase project (owner action), sign-in in the panel
(two to three hours), and an offline queue (one to two hours). The P1 dates assume the Supabase
credentials arrive on 14 December. If they do not, items 6 and 7 slip by the same number of days and
nothing else moves.

## P1 progress, 14 December 2026

Workspace creation, member roles and team invitations are done in the API and covered by tests.
Invitations were a security fix as much as a feature: the join route treated the invite code as
the workspace id, so anyone who knew an id could join that workspace (see SECURITY_REVIEW.md).

Task due dates are done as of 14 December: the field, the computed overdue flag, a migration, a
signed-off panel row, and a layout fix found by screenshot at 430 and 360.

Comments and activity history are done as of 14 December: the endpoints, the panel UI, the RLS
policies for the new table, and a screenshot-verified panel at 430 and 360.

Notifications and duplicate explanations are done as of 14 December: the Home tab lists them, and a
duplicate says what it matched, how similar, and that it is a similarity check rather than a verdict.

Per-resource permissions on shared items are done as of 14 December: `visibility` on every item,
enforced in the feed and the search, with an author control in the panel.

Extension onboarding is done as of 14 December: three first-run steps, dismissed once and remembered.

Workspace settings are done as of 14 December, and with them a class of defect: the panel had three
places that assumed the signed-in user was `user-1`, and all three now read the session.

Saved collections landed last, so **P1 is complete**: workspace creation, invitations, roles, projects
and sprints, task assignment, due dates, comments and activity, search, notifications, saved
collections, progress reporting, workspace settings, per-resource permissions, duplicate
explanations and onboarding.

## P2 progress, 14 December 2026

Three of the nine P2 items are done, and they were chosen in an order the user set: the developer API
and webhooks first, because a team workspace that other tools cannot read is a note-taking app, and
Slack second, because it is the cheapest way to put a workspace event where a distributed team
already looks.

**Developer API.** Workspace-owned keys, hashed at rest, scoped read and write with neither
preselected, shown once and never again, with `last_used_at` in a sentence and a quiet warning at
thirty days. A key whose creator is removed from the workspace keeps reading and is refused on write,
and the refusal is the scope message rather than a membership error, because a key is the workspace's
credential and not the person's.

**Webhook integrations.** Signed deliveries with `X-TeamOS-Signature`, bounded retries on a fixed
backoff, a terminal failed state, automatic disable after ten consecutive failures with the reason
audited, a delivery log that answers "is this working", and secret rotation next to revoke.

**Slack integration, where useful.** A destination kind rather than a second integration, so a
channel inherits the retry policy and the delivery log. It posts Slack's message shape, holds no
signing secret, and escapes titles so a hostile task name cannot mention a channel or forge a link.

Both kinds are visible in the panel as of 14 December: an Integrations section in the Team tab lists
every destination with its state as a sentence, the last few deliveries with what happened to them,
the rotate control next to the destination, and a dead destination that says what killed it and what
to do next. Screenshot-verified at 430 and 360, with no horizontal overflow at 360.

### Deferred, with the reason

**GitHub integration and issue/pull-request references are deferred, not cancelled.** The honest cost
is not the API calls, it is the identity model. Reading issues needs a GitHub App or a token per
workspace, and once TeamOS writes back (a comment, a status, a linked PR) it is acting inside someone
else's repository with a credential we hold. That is a permission surface, a revocation surface and a
support surface, and doing it badly is worse than not having it. What it needs before it starts: a
decision on whose token writes, a scope list short enough to read, and a way for a workspace to remove
the integration without leaving comments behind. The value is real for engineering teams, which is why
it stays on the list, but it is the largest P2 item by a distance and it should not be started next to
a deployment freeze.

**Calendar integration is deferred for a smaller reason.** Team availability views can be built from
what the workspace already knows (assignments, due dates, activity) without asking anyone for calendar
access. Asking for OAuth calendar scopes to render a bar chart is a permission request users are right
to refuse. So the availability and progress views come first, from workspace data, and a calendar
integration only earns its scopes if those views prove insufficient.

Still open in P2: project activity summaries, team availability and progress views, and optional
AI-assisted task organization. The summaries and the views are workspace-data features with no
external credential, which is why they are next.
