# Roadmap

Status vocabulary, fixed: NOT STARTED, AUDITING, IMPLEMENTING, TESTING, BLOCKED, VERIFIED.

Current project status: **TESTING**. P0 is largely implemented and covered by tests, but the live
proof the directive asks for does not exist yet for two items (Supabase sign-in, offline queue), and
the backend is not deployed, so nothing here is VERIFIED.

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
| 7 | Supabase sign-in in the side panel (supabase-js, refresh, sign-out) | 15 December 2026, once the project credentials exist |
| 8 | Offline share queue with replay on reconnect | 16 December 2026 |
| 9 | Fail-closed auth default, rate limiting, audit log for membership and deletion | 17 December 2026 |
| 10 | Object storage for attachments with encryption at rest | 18 December 2026 |

## P2: product depth

| # | Item | Target |
| --- | --- | --- |
| 11 | Real embeddings behind `hydra_service`, with the interface unchanged | 22 December 2026 |
| 12 | AI engine key and a real research run end to end | Blocked on a model key |
| 13 | Side panel design system, and the eight-tab navigation fixed at 430px | 24 December 2026 |
| 14 | Chrome Web Store listing with a signed release | Needs an owner decision and a developer account |

## How the dates were set

The remaining P0 work is small and specific: a Supabase project (owner action), sign-in in the panel
(two to three hours), and an offline queue (one to two hours). The P1 dates assume the Supabase
credentials arrive on 14 December. If they do not, items 6 and 7 slip by the same number of days and
nothing else moves.
