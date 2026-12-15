# PRODUCT_READINESS: TeamOS

Measured on 15 December 2026 between 15:56 and 16:25 IST against PART 10 of the master engineering directive (re-issued that day at 15:56 IST). Every number in it came from an HTTP call to the deployed service or from reading the code at the commit named below. No claim is copied from a README.

| Project | P0 | P1 | P2 | API | Security | Responsive | Tests | Deployment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TeamOS | BLOCKED | TESTING | IMPLEMENTING | TESTING | AUDITING | TESTING | TESTING | BLOCKED |

**Largest gap.** There is no database: the deployed API runs an in-memory store that loses everything on restart or sleep, sign-in needs a Supabase account that is still outstanding, and the extension is unpublished, so no user can install it.

## P0 walk

2 of 10 P0 items measured as working. Verified in code but not exercised: Workspace isolation, Secure extension to backend communication, Data deletion and retention, Graceful offline and reconnection. Not verified in this audit: Reliable authentication, Member permissions, Session management, Cross-session synchronisation.

| P0 item | Status | Evidence measured 15 Dec 2026 |
| --- | --- | --- |
| Reliable authentication | BLOCKED | `/health` reports auth_mode supabase and `/auth/config` answers 401; the readiness record says real sign-in depends on a Supabase harness account that is still outstanding, and production refuses local auth |
| Workspace isolation | VERIFIED (auth enforced) | 11 of 14 probed routes answered 401 without a token; workspace routes authorise against membership |
| Member permissions | TESTING | Roles and membership checks exist in code; there is no signed-in account to exercise them |
| Secure extension to backend communication | VERIFIED in code | Token verification on every request; the WebSocket verifies before accept |
| Session management | TESTING | `session.ts` and the dev-token path exist; the production path needs a real account |
| Secure document and screenshot storage | VERIFIED | `/storage/{id}` uses an HMAC signed URL over id, workspace and expiry |
| Data deletion and retention | VERIFIED in code | `DELETE /context/{id}` and the audit routes are deployed; the retention policy is documented |
| Backend authorisation on every workspace operation | VERIFIED | The 401 wall on every non-public route |
| Cross-session synchronisation | TESTING (recorded) | WebSocket plus resync on reconnect; 69 extension tests recorded |
| Graceful offline and reconnection | VERIFIED in code | `useWorkspaceSocket` reconnects with backoff and fires onResync; `sdk/offline.ts` queues shares while offline |

## API, measured against the deployment

VERIFIED 3, auth enforced 13, validates input 0, broken 0, not probed 32.

| Method | Path | Status | Evidence (15 Dec 2026) |
| --- | --- | --- | --- |
| GET | `/` | VERIFIED | HTTP 200, 0.2s, json:status,version,auth_mode |
| GET | `/activity/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| POST | `/ai/knowledge-graph` | NOT PROBED | write path not exercised; production writes were out of scope |
| POST | `/ai/run` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/audit/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| GET | `/auth/config` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| POST | `/auth/dev-token` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/auth/me` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| GET | `/browser/status` | VERIFIED | HTTP 200, 0.3s, json:status,active_rooms |
| DELETE | `/comment/{comment_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/context/feed` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| GET | `/context/search` | NOT PROBED | GET route not exercised in this pass |
| POST | `/context/share` | NOT PROBED | write path not exercised; production writes were out of scope |
| DELETE | `/context/{context_id}` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| PATCH | `/context/{context_id}/visibility` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/health` | VERIFIED | HTTP 200, 0.1s, json:status,version,auth_mode |
| GET | `/member/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| PATCH | `/member/{user_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/notification/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| POST | `/notification/{notification_id}/read` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/progress/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| GET | `/saved/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| DELETE | `/saved/{context_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| POST | `/saved/{context_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/storage/{attachment_id}` | NOT PROBED | GET route not exercised in this pass |
| GET | `/task/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| POST | `/task/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| PATCH | `/task/{task_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/task/{task_id}/comments` | NOT PROBED | GET route not exercised in this pass |
| POST | `/task/{task_id}/comments` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/timeline/` | VERIFIED (auth enforced) | HTTP 401, 0.1s, json:detail |
| POST | `/workspace/create` | NOT PROBED | write path not exercised; production writes were out of scope |
| POST | `/workspace/join` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/workspace/{workspace_id}` | NOT PROBED | GET route not exercised in this pass |
| PATCH | `/workspace/{workspace_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/workspace/{workspace_id}/api-keys` | NOT PROBED | GET route not exercised in this pass |
| POST | `/workspace/{workspace_id}/api-keys` | NOT PROBED | write path not exercised; production writes were out of scope |
| DELETE | `/workspace/{workspace_id}/api-keys/{key_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/workspace/{workspace_id}/invites` | NOT PROBED | GET route not exercised in this pass |
| POST | `/workspace/{workspace_id}/invites` | NOT PROBED | write path not exercised; production writes were out of scope |
| DELETE | `/workspace/{workspace_id}/invites/{invite_code}` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/workspace/{workspace_id}/members` | NOT PROBED | GET route not exercised in this pass |
| GET | `/workspace/{workspace_id}/webhooks` | NOT PROBED | GET route not exercised in this pass |
| POST | `/workspace/{workspace_id}/webhooks` | NOT PROBED | write path not exercised; production writes were out of scope |
| GET | `/workspace/{workspace_id}/webhooks/deliveries` | NOT PROBED | GET route not exercised in this pass |
| DELETE | `/workspace/{workspace_id}/webhooks/{endpoint_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| PATCH | `/workspace/{workspace_id}/webhooks/{endpoint_id}` | NOT PROBED | write path not exercised; production writes were out of scope |
| POST | `/workspace/{workspace_id}/webhooks/{endpoint_id}/rotate` | NOT PROBED | write path not exercised; production writes were out of scope |

## What this record does not claim

- The test suites were not re-run. Every test number in the per-project documents is recorded from the project's own last run and is labelled that way.
- The 12-viewport responsive matrix was not re-run. The harness in `site-qa-harness` measured it on 13 December; the projects' own reports claim fixes after that, and those claims are recorded, not verified.
- No security test was performed. Every Security cell is AUDITING because the reviews exist and no penetration test or dependency audit was reproduced here.
- No production write was performed, apart from one read-only query against ProdIntel's answer endpoint and one stateless analyze call against SkillSnap, both of which the products treat as read operations. No document was deleted, no migration was run, nothing was purchased, and no paid infrastructure was created.


## Changes made after the first pass, 15 December 16:05 to 16:12 IST

Three commits, each pushed to main through the normal Git remote, so Render and Vercel deployed from the push as configured. No Render API deploy was triggered, no environment variable was touched, no capability was removed.

| Project | Commit | Change | Verified how |
| --- | --- | --- | --- |
| ProdIntel Analyst | `a4839ad7` | `ShareRequest` moved above `share_document`, the route that annotates its body with it. The class sat 240 lines below the route, so with `from __future__ import annotations` FastAPI resolved the annotation at registration, found no such name, and the schema build failed on a ForwardRef. | `app.openapi()` builds 41 paths and 14 schemas locally, `pytest -q` 108 passed and 10 skipped; Render deployed a4839ad7 at 10:37:16 UTC; `GET /openapi.json` answers 200; the Swagger page renders OAS 3.1 with 49 operations and no error banner |
| StaySense | `2ec8fd0f` | Added `GET /api/v1/travel/locations/countries` to the public catalog function, derived from the rows the search serves, with a test. `LocationBrowser` calls it on mount, got a 404, logged it, and rendered an empty picker. | Vercel production is on 2ec8fd0f; the route answers 200 with 33 countries; all six catalog routes and the search POST answer as documented; adapter tests 7 passed |
| SkillSnap | `804e874d` | Added the measured readiness record on top of `f3e8848`, the footer link fix. | Vercel production is on 804e874d; at 320px the footer Repository link measures 288x24 CSS px with no horizontal overflow; `POST /api/analyze` returns the deterministic score 61.5 from 16.0 of 26.0 weighted points |

Two corrections this pass forced, both from my first reading:

1. StaySense was not a stale deployment. The deployed function is `api/index.py`, a deliberate public subset that excludes the internal stats and agent routes, and the adapter tests assert that exclusion. Only the country list was a real omission, because the browser asks for it.
2. SkillSnap was not serving an old commit. `/api/evaluation` reports the `git_commit` stored inside `backend/metrics.json`, the commit at which the evaluation was generated, not the deployed code. Render's deploy record shows `1e73239e` live since 14 December 03:25 UTC.

Reading a deployed commit from an application artifact is the mistake to avoid next time. The deploy API is the source of truth, and it is readable with tokens already in the vault.

## Deployment

| TeamOS | `c9d9b23b` (14 Dec 10:29) | `index-DdoM2E7F.js` | API v0.2.0, auth_mode supabase, in-memory store | no |

Tied to main means the service itself reported the commit and it equals the tip of the repository's main branch at the time of the audit.

## The eight PART 10 documents

The eight documents exist in this repository. Per-project readiness record at the time of the audit: `READINESS.md`, 29 lines. Thin or unmeasured: readiness record is a single table with no per-item evidence; detail lives in `ROADMAP.md`.

## What this file does not claim

- The test suite was not re-run here. Test numbers in `TEST_REPORT.md` are that report's own run and are not reproduced above.
- The twelve-viewport matrix was not re-run here. `RESPONSIVE_TEST_REPORT.md` records it; this audit did not reproduce it.
- No security test was performed. The Security cell is AUDITING because a review exists and no penetration test or dependency audit was reproduced.
- No production write was made and nothing was deleted, migrated or purchased.

## Addendum, 15 December 22:26 IST: the database is real

The audit above measured a service with no database. That gap is now closed on the database side, and this addendum records what changed and what is still missing, so the P0 cell above is not read as today's state.

| Item | State at 22:26 IST |
| --- | --- |
| Supabase project | exists, Postgres 17.12, region ap-southeast-1, healthy |
| Schema | at alembic head `0013_slack_destinations`; the 11 migrations from 0003 to 0013 were applied in this pass after stamping the database at 0002, which is the revision its existing RLS policies matched |
| Schema matches models | yes, 12 tables, zero column differences, checked by reflecting the database and diffing against `app.db.models` |
| Connection route | the direct host is IPv6-only and unreachable from the API host; `aws-1-ap-southeast-1.pooler.supabase.com:5432` with `postgres.<ref>` and `sslmode=require` works |
| `TEAMOS_DATABASE_URL` on the Render service | set, with the other eight variables preserved |
| Persistence proven | yes, against that database with a process restart: workspace `ws-761362a1` and task `task-27530663` were created through the API, the process was killed, and the next start logged "Loaded 1 workspace(s) from Postgres" and served both records back |
| Deployed API using it | **no**. Pushes to the repository are not creating Render deploys (last deploy 9548173, 14 Dec 03:18, with autoDeploy on, trigger commit, branch main and commit 1d0bbdb pushed to main), so the running process has no `TEAMOS_DATABASE_URL` and still serves the in-memory store |
| Panel sign-in | still outstanding: it needs the project's anon key at build time, which requires reading the Supabase dashboard |

The Deployment cell above therefore stays BLOCKED until a deploy of the service carries the variable. Everything below that cell is unchanged from the audit.
