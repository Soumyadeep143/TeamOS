# TeamOS production audit

Audited 13 December 2026 against commit `7d74ae7` plus the landing page work in this branch.
Every claim below was checked by running the code, calling the routes, or loading the built
extension in a browser. Tags: **PASS**, **FAIL**, **MISSING**, **BLOCKED**, **NOT APPLICABLE**.

## Extension installation and permissions, measured 14 December 2026

Run against the unpacked Plasmo build in Chromium, not read off the source: the manifest was
read, then every claim below was checked in the running extension.

### What the manifest granted, before this pass

`permissions`: `sidePanel`, `storage`, `tabs`, `scripting`, `contextMenus`, `notifications`.
`host_permissions`: `<all_urls>`. Content script on `<all_urls>`. `web_accessible_resources`:
`sidepanel.html` for `<all_urls>`. Background: a service worker. `chrome.permissions.getAll()`
in the running extension matched the manifest exactly.

### Granted versus needed, after this pass

| Permission | Needed? | Evidence |
| --- | --- | --- |
| `sidePanel` | Yes | The product is a Chrome side panel; the popup now opens it through `chrome.sidePanel.open`, and a SIDE_PANEL context with `sidepanel.html` appears in `chrome.runtime.getContexts` after a real button click |
| `storage` | Yes | After a session, `chrome.storage.local` holds exactly one key, `teamos.session`, 361 bytes. Nothing else is stored |
| `tabs` | No | **Removed and retested.** `chrome.tabs.query` and `chrome.tabs.get` still return `url` and `title` because `<all_urls>` is granted. With `tabs` gone, presence still posted (`PATCH /member/user-1 200 OK`) and the popup still opened the panel |
| `scripting` | No | No call to `chrome.scripting` or `executeScript` anywhere in `src`. **Removed**; the build loads without it |
| `contextMenus` | Yes | Two menus are created on install and the click handler shares the page or the selection |
| `notifications` | Yes | The context-menu share posts a notification on success. Its icon was broken and is fixed: it pointed at `assets/icon.png`, which the build never emitted, so the notification could not show. It now loads the icon through a build-time asset import, and a check in the running extension confirms the icon URL returns 200 while the old path fails |
| `<all_urls>` host | Yes, but wide | Presence reads any site and `captureVisibleTab` needs the host grant. A store reviewer will ask why every site |
| `web_accessible_resources` for `sidepanel.html` | No | **Removed.** It existed only so a content script could inject the panel as an iframe. As written, any web page could embed the panel page |
| Content script on `<all_urls>` | No | **Removed.** It ran in every tab, logged to every page's console, and injected a 400px iframe, for a button that now calls the side panel API directly |

The shipped manifest is now four permissions - `sidePanel`, `storage`, `contextMenus`,
`notifications` - plus `host_permissions: <all_urls>`, and nothing else. No content script, no web
accessible resources. It started the night with six permissions, a content script on every page and
a web accessible panel page.

### The decision not taken, recorded so it is not lost

The content script also had a defensible version: keep it, but inject on demand with
`chrome.scripting.executeScript` when the user asks, which needs `scripting` back and removes the
script from every page. That trade (a permission the user can see at install, versus a script that
runs everywhere) is a product call and was left alone rather than decided at the end of a run.

### What leaves the browser

Presence sends `Active on <domain>`. The path, query string, fragment, port and page title are not
sent, and browser and extension pages are skipped.

The title was the interesting part. An earlier version appended the first thirty characters of the
page title, which is the wrong default for a workspace tool: on a bank statement, a medical portal
or a private message thread the title is the most sensitive string on the page. Domain-only is the
safer default, so the detail was dropped rather than made opt-in. That rule lives in
`apps/extension/src/presence.ts` with tests that pin it, including that a URL carrying a path, an
account number and a fragment produces none of them.

`chrome.storage.local` after a session holds only the session record. No page content, no
screenshots, no queue once it drains.

### Presence: an open defect, root-caused and fixed in this pass

Before the fix, three instrumented runs showed **zero** `PATCH /member/{user_id}` requests reaching
the backend, while the seeded member record still showed activity. The product claim was broken.

The cause was found by recording each step of the worker's presence path into
`chrome.storage.local` and reading it back, because a worker's console is not reachable from the
panel. The trail showed:

1. The first event is the browser activating its own `about:blank` tab.
2. That event queued a flush and set a `isDebouncing` guard.
3. The two real navigations arrived inside the three-second window and were **dropped** by the
   guard instead of folded into the queued flush.
4. The queued flush then ran on `about:blank`, which is not an http page, so it sent nothing. No
   later event arrived, so presence never fired at all.

The fix replaces the boolean guard with a coalescing scheduler that keeps the newest tab and flushes
that one (`apps/extension/src/presence-scheduler.ts`, four tests; the first test fails on the old
guard by asserting the flushed URL is the newest page, not the first one).

Proven in the running build, same harness: the trail ends `updatePresence` →
`loadSession { userId: "user-1" }` → `patchOk { activity: "Active on www.iana.org" }`, and the
backend logged `PATCH /member/user-1 HTTP/1.1 200 OK`. One request, the right page, the domain only.

A second defect was fixed on the way: the worker posted presence as a hardcoded `"user-1"`. With a
real account that call would either be refused or attribute one person's activity to another. It now
loads the stored session and posts as the signed-in user, and skips when there is no session.

Known limits of the fix, stated rather than implied: a browser that kills the worker inside the
three-second window loses that update, and presence fires on tab activation and completed
navigation, not on every scroll or SPA route change.

## Audit refresh, 14 December 2026

The body below was audited against `7d74ae7`. Since then the following changed, each with
its own tests; read this section as the current state and the body as the original audit.

| Item | State now | Tag |
| --- | --- | --- |
| Authentication | Supabase tokens verified against the project's published ES256 key; local HS256 for development; malformed tokens are 401, not 500 | PASS, real-account proof BLOCKED |
| Algorithm choice | The project's published keys decide the algorithms, not the token header | PASS |
| Workspace isolation | Membership required on every workspace route; non-membership is 403 with no id disclosure | PASS |
| Member permissions | Owner, admin, member; self-or-role rule on presence and deletion | PASS |
| Row level security | 12 policies over 7 tables, applied and attacked on a real Postgres, anon revoked at the privilege layer | PASS |
| Persistence | Write-through to Postgres; the store loads from the database at startup; in-memory stays the test default | PASS, single instance only |
| First sign-in | An account with no membership gets a workspace as owner | PASS |
| Extension WebSocket | `uvicorn[standard]` dependency added; a real PAGE_SHARED frame arrives on the socket | PASS |
| Cross-session sync | Two panels from the unpacked build: a share in one appeared in the other in about 270ms | PASS |
| Offline and reconnect | Queue notice with a retry action; the queued share flushes after the backend returns | PASS |
| Landing headers | CSP, HSTS, X-Frame-Options, Referrer-Policy, Permissions-Policy defined in `vercel.json` | IN REPO, NOT LIVE |
| Live deployment | Site serves `e5eeae8`, older than the repository; the account-wide Vercel cap is exhausted | BLOCKED |

## 1. Frontend

| Item | Finding | Tag |
| --- | --- | --- |
| Extension framework | Plasmo 0.90.5, Manifest V3, React 19, TypeScript. `plasmo build` produces `build/chrome-mv3-prod` | PASS |
| Panel structure | One shell (`sidepanel.tsx`) with eight tab components under `sidepanel/`. Tab switching verified in a browser | PASS |
| Styling system | Inline style objects duplicated across components. No tokens, no shared primitives, no dark/light handling | FAIL |
| Panel navigation at 430px | Was FAIL: eight tabs at `minWidth: 56px` needed horizontal scrolling. Fixed: tabs are `flex: 1 1 0` with `minWidth: 0`, 14px icons, 9px labels. Measured `scrollWidth == clientWidth` on the strip at 430, 380 and 340px with all eight tabs rendered | PASS (local build, not yet deployed) |
| Panel page background | Was FAIL: no body margin reset, so the browser's default 8px margin showed as a white gutter around the dark panel, with the scrollbar over the right edge. Now `html,body{margin:0;padding:0;background:#0b1220}` in both the panel and the popup; captures have no light pixels on their outer ring | PASS |
| Popup | Renders, and its one action posts `TOGGLE_SIDEBAR` to the active tab, falling back to opening the dashboard URL | PASS |
| Landing page | Vite + React + TS, eight sections, responsive at twelve viewports, 26 tests | PASS |
| Landing page framework choice | Separate `landing/` package outside the pnpm workspace, so the extension build is untouched | PASS |

| RLS migration | `0002_row_level_security` emitted a USING clause on the INSERT policy `memberships_insert_admin`, which Postgres rejects, taking the migration down. Fixed to WITH CHECK only, with grants to `authenticated` and a revoke of all privileges from `anon`. Applied and attacked on a real Postgres by `tests/test_rls_postgres.py` | PASS |
## 2. Backend

| Item | Finding | Tag |
| --- | --- | --- |
| Framework | FastAPI 0.162 with Pydantic v2 schemas | PASS |
| Routes | 17 routes across workspace, member, context, task, progress, notification, timeline, AI, knowledge graph, browser status, health | PASS |
| Request validation | Pydantic models reject empty titles and bad status enums; verified with real requests | PASS |
| WebSocket dependency | Was FAIL: `uvicorn` without `[standard]` left no WebSocket library, so `/ws/...` returned 404 on a fresh install. Now `uvicorn[standard]`; verified by connecting and receiving a `PAGE_SHARED` frame | PASS |
| WebSocket | `manager.broadcast_all` fans events out to connected clients; panel re-fetches on event | PASS |
| Browser service | `/browser/status` returns the literal string `browser service placeholder` | MISSING |
| CORS | Methods and headers allowlisted; credentials off because auth is a bearer header, which is what makes the wildcard origin safe for a `chrome-extension://` caller | PASS |
| Error handling | Services raise `HTTPException` with status codes; AI run failures broadcast `AI_FAILED` | PASS |

## 3. Database and persistence

| Item | Finding | Tag |
| --- | --- | --- |
| Data store | `app/core/store.py` is an in-process `MemoryStore`. Restarting the service erases the workspace | FAIL |
| Postgres / Redis | Defined in `infra/docker/docker-compose.yml` and in the architecture notes, not used by the running service | MISSING |
| Migrations | Alembic configured, models in `app/db/models.py`, initial migration applied and verified against a temporary database by 5 tests. Not applied to a real Postgres yet | IMPLEMENTING |
| Seeding | `_init_demo_data()` seeds one workspace, two members, one task and one context on import | PASS |
| Attachments | Screenshots stored on disk (0600) with a seven day retention sweep and delete-on-delete; no object store yet | PASS with caveat |

## 4. External integrations

| Item | Finding | Tag |
| --- | --- | --- |
| AI engine | `apps/ai-engine` (Planner, BrowserAgent, Summarizer) imported in process by `ai_engine_client`. Needs a model key | BLOCKED |
| HydraDB | `hydra_service` implements cosine similarity over word counts and a dict graph. The real client is not wired | MISSING |
| Gemini / OpenAI | Referenced in `.env.example`; not called anywhere in the running backend | NOT APPLICABLE until the engine is configured |

## 5. Auth and authorisation

Updated 13 December 2026: authentication and workspace isolation were implemented in this pass.

| Item | Finding | Tag |
| --- | --- | --- |
| User identity | Taken from the verified token subject (`get_principal`); no route accepts a user id from the body | PASS |
| Session / token | Bearer token on every workspace route, verified for signature, audience and expiry; WebSocket token verified before accept | PASS |
| Workspace membership | `db.memberships[workspace_id][user_id]` with roles owner/admin/member; non-membership is 403 | PASS |
| Cross-workspace reads | Refused on feed, tasks, members, search and workspace read, with a test for each | PASS |
| Role checks | Own presence only for members, admin/owner for others, author or admin to delete a share | PASS |
| Supabase accounts | Verifier implemented against the project JWKS; no project configured, so no real account has signed in | BLOCKED |
| Offline share queue | Shares made during an outage are queued in `chrome.storage.local`, replayed oldest first, and a 4xx is never queued. Proven in a browser | PASS |
| Cold start handling | The panel names the free Render instance, the sleep window and the wake time, reports attempt and elapsed wait, exposes a progressbar, and recovers on its own. 7 browser checks | PASS |
| Warm-up loops | None in this repository: no cron ping, no self-ping, no external uptime checker. Searched the whole tree | PASS (nothing to remove) |
| Panel sign-in via Supabase | Sign-in form, password grant and refresh path are written and build clean; untested until a project exists | BLOCKED |

## 6. Configuration

| Item | Finding | Tag |
| --- | --- | --- |
| Env template | `.env.example` documents DB, Redis, HydraDB and model keys | PASS |
| API base URL | `packages/config` reads `process.env.API_BASE_URL`, defaulting to `http://localhost:8000` at build time | PASS |
| Secrets in repo | None found in tracked files | PASS |

## 7. Background jobs

| Item | Finding | Tag |
| --- | --- | --- |
| Presence tracking | Event-driven in the extension: `tabs.onActivated` and `tabs.onUpdated`, debounced three seconds | PASS |
| Scheduled jobs | None, and none required by the current product surface | NOT APPLICABLE |

## 8. Deployment

| Item | Finding | Tag |
| --- | --- | --- |
| Extension distribution | Not published. No Chrome Web Store listing, no release artefact. Install is unpacked from a local build | BLOCKED |
| Landing page | Vercel project `teamos-landing`, root `landing`, push to `main` deploys itself | PASS |
| Backend hosting | No deployed backend. The extension expects `localhost:8000` | MISSING |
| CI | `infra/github-actions/ci.yml` exists; no status badge or run evidence recorded in the repo | MISSING |

## 9. Tests and coverage

| Suite | Result | Tag |
| --- | --- | --- |
| Backend `pytest` | 12 passed in 0.32s (health, workspace create/join/read, members, context share/feed/search, tasks, progress, timeline, notifications, duplicate detection) | PASS |
| Landing `vitest` | 26 passed across similarity, progress, feed operations and screenshot assets | PASS |
| Extension unit tests | None. `apps/extension` has no test runner configured | MISSING |
| Extension browser test | 13 of 13 checks passed in Chromium 131 with the extension loaded unpacked. See `TEST_REPORT.md` | PASS |

## 10. Current responsive faults

| Surface | Finding | Tag |
| --- | --- | --- |
| Landing page | No horizontal overflow at any of the twelve viewports after the fixes in this pass (320 through 1920) | PASS |
| Landing page touch targets | Compact buttons were 38px tall; raised to 44px below 700px | FAIL, fixed |
| Sticky header over content | Was FAIL: a translucent sticky header let body text ghost through the bar. Now an opaque base colour plus a copy of the page gradients, a bottom border and shadow, with `scroll-margin-top` on sections | PASS (local build) |
| Side panel at 430px | Nav strip no longer overflows: `overflowX: auto` removed, all eight tabs fit at 430, 380 and 340px | PASS (local build) |
| Side panel below 430px | Eight tabs still fit at 340px with 9px labels; below 340px is untested | NOT APPLICABLE below 340px |

## What would move this project to VERIFIED

1. Persist to Postgres with migrations, and prove a restart keeps the workspace.
2. Add authentication and stop hardcoding `user-1`.
3. Wire a real vector store behind `hydra_service`, or label the feature as lexical matching in the panel.
4. ~~Fix the side panel navigation so eight tabs fit without scrolling.~~ Done in the local build; verified at 430/380/340px.
5. Configure the AI engine key and prove one real research run end to end.
6. Publish the extension, or publish a release zip with install steps.
