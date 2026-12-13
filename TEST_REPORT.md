# Test report

Run on 13 December 2026. Commands, output and the exact environment are recorded below.

## Backend: pytest

```
$ cd apps/backend && python3 -m pytest -q
63 passed, 14 warnings in 0.89s
```

The original 12 behaviour tests are preserved; each now authenticates with a real signed token
instead of hitting an open route. Added in the authentication pass:

- `tests/test_auth.py` (31): missing, malformed, forged, wrong-audience and expired tokens all 401;
  identity endpoint lists only the caller's workspaces; cross-workspace reads of feed, tasks, members,
  search and workspace metadata all 403; two members of one workspace can read it; shares land only in
  the caller's workspace; member cannot edit another member's presence while an owner can; member
  cannot delete another author's share while the author can; websocket without a token, as a
  non-member, and with a valid member token; broadcasts do not cross workspace rooms; dev tokens are
  refused to non-loopback clients and absent in supabase mode.
- `tests/test_migrations.py` (5): the real Alembic migration is applied to a temporary database and
  every table is checked; each workspace-scoped table has a `workspace_id` index; the membership
  unique constraint rejects a duplicate row; a full record round-trips through the ORM; and the schema
  is compared against the in-memory store so the two cannot drift. That comparison caught a real
  omission (`tasks.created_at`), which was added to the store and now also drives the timeline
  timestamp instead of the workspace creation date.
- `tests/test_storage.py` (13): upload writes a 0600 file and returns only an id; signed URL serves
  the bytes; tampered signature 403; signature bound to its workspace; expired signature 403;
  unsupported MIME 415; oversized 413; deleting the share removes the file from disk; retention sweep
  removes expired files; expired attachment 410 even with a fresh signature; cross-workspace read by
  id 404; owner delete allowed; non-owner delete 403.

Coverage of the suite in `apps/backend/tests/test_main.py`: health, workspace create, workspace
read, workspace not found, join, member list, member update, context share, context feed, context
search, duplicate detection, tasks, progress, timeline and notifications. The fixture resets the
in-memory store between tests, so the order of the suite does not matter.

## Extension: vitest

```
$ cd apps/extension && pnpm exec vitest run
Test Files  2 passed (2)
     Tests  16 passed (16)
```

`tests/cold-start.test.ts` (8): the retry backoff runs 2s, 4s, 8s, 16s and caps at 30s; the waiting
text names the attempt, the elapsed wait and the next retry; the hint names the free Render instance,
the 15 minute sleep and the roughly one minute wake; and the text never claims the request succeeded.

`tests/offline-queue.test.ts`: enqueue persists with attempts at zero; flush sends in order and
clears; a failure keeps the item, records the error and stops the run so a dead backend is not
hammered; a partial success keeps the tail; an empty queue is a no-op; a later flush drains; and
`classifySendError` separates a 4xx refusal from a retryable network or 5xx failure.

## Landing page: vitest

```
$ cd landing && npx vitest run
Test Files  4 passed (4)
Tests       26 passed (26)
```

- `tests/similarity.test.ts` (11): vectorisation, cosine behaviour at 0 and 1, the 0.8 threshold,
  best-candidate selection, custom thresholds.
- `tests/progress.test.ts` (4): checklist roll-up, per-member progress, a task with no checklist
  counting as one item, the empty-sprint early return that matches the backend.
- `tests/feed.test.ts` (9): sort order, immutability, merge semantics, contributor de-duplication,
  member and text filters, URL search, relative timestamps.
- `tests/assets.test.ts` (2): every screenshot the page references exists and carries real image
  data, so a broken frame fails the build rather than shipping.

## Extension: browser checks, authenticated

Playwright drove Chromium 131 with `--load-extension=apps/extension/build/chrome-mv3-prod` and the
FastAPI service running on `127.0.0.1:8000`. Thirteen checks, all passing:

```
PASS | extension service worker registers | hgaefboedafeimlnfggoeklmdbalmgop
PASS | popup renders TeamOS heading and open action
PASS | home tab shows workspace from backend | TeamOS Demo Workspace
PASS | home tab shows live member count
PASS | tab renders: Team
PASS | tab renders: Feed
PASS | tab renders: Tasks
PASS | tab renders: AI Agent
PASS | tab renders: Graph
PASS | tab renders: Search
PASS | tab renders: Timeline
PASS | sharing from the panel writes through to the backend | 1 -> 2
PASS | presence endpoint returns member state | Soumyadeep: online
SUMMARY 13/13 checks passed
```

Second run, after authentication was added (`/tmp/shots/ext-auth-test.js`):

```
PASS | backend rejects an unauthenticated feed read | HTTP 401
PASS | backend rejects an unauthenticated task read | HTTP 401
PASS | token identifies the caller and their workspace | user-1 role=owner ws=demo-workspace-123
PASS | panel bootstraps a session without a bundled credential
PASS | panel renders workspace data after authentication | TeamOS Demo Workspace
PASS | session is stored in chrome.storage.local | {"hasToken":true,"workspaceId":"demo-workspace-123","userId":"user-1"}
PASS | sharing from the panel writes through with the session identity | 1 -> 2
PASS | the share is attributed to the authenticated user | created_by=user-1
PASS | tab renders with auth: Tasks
PASS | tab renders with auth: Team
PASS | tab renders with auth: Timeline
SUMMARY 11/11 checks passed
```

The share check is the important one: it types a URL into the panel's composer, clicks Share to
Feed, and then confirms by calling `GET /context/feed` that the item count went from 1 to 2. The UI
is not faking a success state.

## Offline queue: browser proof

Playwright, extension loaded unpacked, backend killed and restarted mid-run (`/tmp/shots/queue-test.js`):

```
PASS | panel is authenticated and rendering before the outage | feed=1
PASS | panel reports the share was saved locally | Saved locally. It will send when the backend is reachable again.
PASS | the share is in the offline queue, not lost | [{"title":"example.com","attempts":0}]
PASS | the replayed share reached the backend after reconnect | feed size after restart=2
PASS | that share was absent before the outage | feed size before=1
PASS | the queue is empty after the replay | queued=0
SUMMARY 6/6 checks passed
```

One correction to that script is worth recording: the first version asserted `feedAfter.length ===
feedBefore + 1`. That passed on one run and failed on the next, because the backend restart resets the
in-memory store, so the counts before and after are not comparable. The assertion is now content based
(the queued URL is present after the replay and absent before it), which is what the check was always
meant to prove. The flakiness was in the test, not in the queue.

## Cold start: browser proof

Backend deliberately down when the panel opened, then started mid-run (`/tmp/shots/cold-test.js`):

```
PASS | panel names the wait instead of failing silently | Waiting for the backend, attempt 2
PASS | the message names the free instance and the wake time
PASS | it says nothing is kept warm on purpose
PASS | elapsed wait is reported | Waited 2s so far
PASS | a progress element exposes the wait to assistive tech
PASS | it does not claim the backend is ready
PASS | panel recovers once the backend answers
SUMMARY 7/7 checks passed
```

## Landing page: interaction checks

Run against the live deployment at https://teamos-landing.vercel.app:

```
SIZE 390 overflow=0
SIZE 768 overflow=0
SIZE 1366 overflow=0
SIZE 1920 overflow=0
DUP_ON_LIVE true
MERGED true
CONSOLE_ERRORS []
```

Duplicate detection fired at 83% word overlap on the sample text, merging incremented the mention
count to two, and the page logged no console errors.

### The two sample buttons, after a defect found in review

"Try a new note" used to fill the composer with a note that the duplicate check flagged at 86% word
overlap against the seeded "Anthropic: effective context engineering" item, so a visitor following
the label got a "similar item found" prompt instead of a fresh share. The sample is now a genuinely
new note (a design-review note, unrelated to anything in the seed feed).

`landing/tests/samples.test.ts` pins the contract: the duplicate sample must be flagged at or above
0.8, and the fresh sample must not be flagged at all. It failed on the old text, which is how the
defect was confirmed, and passes on the new one. In the browser, "Try a new note" then Share now
adds a fifth feed item with no prompt, and "Try a duplicate" then Share still raises the alert at 83%.

## Production build

```
$ npm run build
tsc -b && vite build
dist/index.html                   1.57 kB │ gzip:   0.70 kB
dist/assets/style-*.css          18.36 kB │ gzip:   4.87 kB
dist/assets/index-*.js          176.76 kB │ gzip:  56.16 kB
✓ built in 1.00s
```

## Lighthouse

Measured on the live URL with Lighthouse 12.2.1, Chromium 131 headless.

| Run | Performance | Accessibility | Best practices | SEO | LCP | CLS | TBT |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Desktop preset | 97 to 99 | 100 | 100 | 100 | 0.8 to 1.1s | 0 | 0 to 10ms |
| Mobile, simulated slow 4G and 4x CPU | 71 to 89 | 100 | 100 | 100 | 3.0 to 5.7s | 0 | 0 to 30ms |

The mobile spread is real: two runs on consecutive deployments scored 89 and 71. The LCP element is
the hero heading, and it waits on the Inter web font under throttling. Self-hosting the font is the
fix, and it has not been done yet.

## Landing page: security headers and demo under CSP

The production build was served by a local server replaying the exact headers from
`landing/vercel.json`, then loaded with Playwright Chromium 131.

| Check | Result |
| --- | --- |
| CSP violations at 390x844 and 1366x768 | 0 |
| Console errors, page errors | 0 |
| Fonts served from `/fonts/*` | Inter and JetBrains Mono both loaded, `document.fonts.check` true |
| Demo duplicate detection | "Try a duplicate" then Share raised the similar-item alert, 83% word overlap against "Browser Use competitor analysis" |
| Demo share | "Share anyway" grew the feed from 4 to 5 items |
| Demo checklist recalculation | Unchecking a done item moved sprint progress from 67% to 50% |
| Horizontal overflow | `scrollWidth == innerWidth` at both widths |
| Lighthouse on the header-replayed build | performance 95, accessibility 100, best-practices 100, SEO 100, LCP 2.6s, FCP 2.0s, CLS 0, TBT 20ms |

Before self-hosting the fonts the same build scored 87 with LCP 3.2s, because the font stylesheet was
a render-blocking third-party request.

## WebSocket: a missing dependency, found and fixed

Capturing the panel screenshots turned this up: the socket route answered 404 and uvicorn logged
"Unsupported upgrade request. No supported WebSocket library detected". The dependency was
`uvicorn>=0.23.0`, the bare server, which has no WebSocket implementation; a fresh install therefore
had no live presence or feed events at all, and nothing in the README said so.

Cause named, then fixed by depending on `uvicorn[standard]>=0.23.0`. Proof after installing the
library, against a running backend: the client connected to `/ws/<workspace>` (log line "WebSocket
connected to workspace demo-workspace-123"), a `POST /context/share` over REST produced
`{"event":"PAGE_SHARED", ...}` on the socket within a second. Before the fix the same client got a
404 on the upgrade.

## Sticky header: overlap check

A defect found in review, not by any earlier test: the sticky header was translucent
(`rgba(6, 11, 24, 0.72)` plus `backdrop-filter: blur(14px)`), so body text scrolled through it as a
ghost instead of passing cleanly beneath. Every overflow and touch-target test passed while it was
there, because nothing was wider than the viewport and nothing was under 24px; the text was simply
painted under a see-through bar.

**Fix.** The header now paints an opaque base colour with a copy of the page's two viewport-fixed
radial gradients, so it still blends with the page instead of sitting on it as a flat band, and
content is cut cleanly at its bottom border. Sections also carry `scroll-margin-top: 88px`, so an
anchor jump lands below the bar (measured gap 23 to 24px at 390 and 1366).

**The class-level check** is `landing/scripts/check-overlap.mjs`. It renders the built page, then at
twelve scroll offsets in five viewports (360x800, 390x844, 768x1024, 1366x768, 1920x1080) screenshots
the header box itself and compares the bands. An opaque header produces a pixel-identical band at
every offset; a translucent one does not.

| Run | Result |
| --- | --- |
| Current build | PASS, 60 bands, all identical, header `rgb(6, 11, 24)` with alpha 1, `backdrop-filter: none` |
| Control: same build with the old translucent rule injected | FAIL, 10 problems (alpha 0.72 and changing bands), which is what shows the check catches the defect |

Run it with a Playwright build:

```bash
cd landing && npm run build
npx vite preview --port 4173 &
PLAYWRIGHT=<path>/playwright-core CHROME_PATH=<path>/chrome node scripts/check-overlap.mjs http://127.0.0.1:4173/
```

`landing/tests/nav-opacity.test.ts` adds four unit assertions on the stylesheet so the source cannot
drift back to a see-through header: an opaque `background-color`, no `backdrop-filter`, a border or
shadow on the scrolled state, and `scroll-margin-top` on sections. The landing suite is 30 tests.

## Hero capture: white gutter and frame framing

The reshoot exposed a second defect, this one in the extension rather than the site. The panel page had
no body reset, so the browser's default 8px margin showed as a white gutter down both sides of the dark
panel, with a scrollbar painted over the right edge. In the hero that white band sat directly beside the
last tab and read as "Timeline" being clipped by the device frame.

**Fix.** The side panel and the popup now inject `html,body{margin:0;padding:0;background:#0b1220}`
before rendering. The captures are 430x880 with the panel background out to every edge: the outer ring
of `02-dashboard.png` is `rgb(15, 23, 42)` on all four sides, and the tab strip's last edge sits 2px
inside the image, which is itself 11px inside the frame.

**The check** is `landing/scripts/check-hero-shot.mjs`. At three viewports it asserts the hero image
sits inside the frame with margins equal to within 1px and at least 8px on every side, that its
rendered aspect matches its natural aspect (so nothing is cropped), and that the outer ring of the
source capture carries no light pixel (luminance over 90), which is what the white gutter was.

| Run | Result |
| --- | --- |
| Current capture | PASS |
| Control: the previous capture with the white gutter restored | FAIL, 3 problems, max edge luminance 255 |

## Row level security: real Postgres

`tests/test_rls.py` reads the migration and runs the chain on SQLite, which cannot
prove a policy filters anything. `tests/test_rls_postgres.py` does, against a real
Postgres server: the migration chain is applied with `alembic upgrade head` and then
attacked from a role that is not the table owner, with `request.jwt.claims` set the way
Supabase sets it.

| Check | Result |
| --- | --- |
| `alembic upgrade head` on Postgres | applied, revision `0002_row_level_security` |
| Tables with RLS enabled | 7 of 7 |
| Policies per table | workspaces 3, memberships 3, members 2, tasks 1, contexts 1, notifications 1, attachments 1 = 12 |
| INSERT policy shape | `memberships_insert_admin` has a WITH CHECK and no USING |
| anon | refused at the privilege layer on SELECT, INSERT, UPDATE and DELETE for all seven tables |
| authenticated | holds all four privileges on all seven tables |
| Member of workspace A | sees only A's task, only A's workspace, only A's context, and only their own membership row |
| Insert into workspace B | refused, "new row violates row-level security policy" |
| No identity at all | sees zero tasks and zero workspaces |

**No skip.** With `TEAMOS_TEST_DATABASE_URL` set the module uses that database; without
it, it starts a real Postgres through the `pgserver` package in a temporary directory
and stops it afterwards. If neither is available the test fails with an instruction
rather than skipping, because a skipped security test reads as a passing one. The
`test` extra now carries `psycopg[binary]` and `pgserver`.

**Control.** Reinstating the old `using (...)` clause on the INSERT policy makes the
module fail with `psycopg.errors.SyntaxError: only WITH CHECK expression allowed for
INSERT`, which is the defect that had shipped.

Backend suite: 77 passed, 0 skipped.

## Supabase token verification

Two modules, one with a stand-in JWKS endpoint and one against the real project.

`tests/test_jwks_verification.py` (14 tests) serves a JWKS document from a local HTTP
server and signs tokens with locally generated keys, so the real fetch, JSON parse, key
selection, signature, audience and expiry checks all run. It covers a valid RS256 token,
a token signed by a different key wearing the published kid, an unknown kid when two
keys are published, a token with no kid when one key is published, wrong audience,
expired token, HS256 against a project that publishes keys (refused), HS256 against a
legacy project with no keys (accepted only with the secret), an unreachable JWKS, a 500
from the JWKS endpoint, the cache serving three verifications from one fetch, and a
malformed bearer value answering 401 rather than 500.

`tests/test_supabase_project.py` (4 tests) runs against the real project when
`TEAMOS_SUPABASE_URL` is set. Against `https://dpgwfhhkflbayhjrqwjx.supabase.co` the
project publishes one ES256 (P-256) key, kid `c45f614e-7342-47fb-aa93-f54930bbe6d7`.
Our verifier fetches it, selects it by kid, refuses a token forged with our own P-256 key
under that kid, refuses an HS256 token outright because the project publishes asymmetric
keys, and refuses a garbage token.

**A hardening change came out of this.** The verifier used to pick the algorithm from the
token's own header, so an HS256 token would be checked against the legacy shared secret
even for a project that publishes asymmetric keys. It now fetches the project's keys
first: keys published means asymmetric algorithms only; no keys published means the
legacy HS256 secret, and a JWKS fetch failure fails closed rather than falling through.
The empty-keys answer is cached, so a legacy project does not refetch on every request.

## Live Supabase project: what the client key proves

Against `https://dpgwfhhkflbayhjrqwjx.supabase.co` with the project's publishable key
(`sb_publishable_...`, not a JWT). Nothing here writes a row and no user was created.

| Check | Result |
| --- | --- |
| `GET /auth/v1/settings` with the key | 200; email provider enabled, `disable_signup: false`, `mailer_autoconfirm: false` |
| `POST /auth/v1/token?grant_type=password` for an address that does not exist | 400 `invalid_credentials`, "Invalid login credentials" |
| The same request with a deliberately wrong key | 401 "Invalid API key", which is how we know the first answer means the key was accepted |
| `GET /rest/v1/tasks` with the key | 401 `42501` "permission denied for table tasks", so the anon revoke holds at the REST layer with the real key |
| Our own client, `apps/extension/tests/supabase-live.test.ts` | 3 tests pass against the project: the key is accepted and a missing account is reported as invalid credentials, a rejected key surfaces as a key error rather than a wrong password, and the REST read is refused |

**A build-time defect came out of this.** Plasmo inlines only `PLASMO_PUBLIC_`
variables, so the config's bare `process.env.SUPABASE_URL` compiled to `undefined`: a
built extension could never carry a Supabase project, and sign-in would always report
"not configured" whatever the build environment held. The config now reads the
`PLASMO_PUBLIC_` names first. Verified by building with them set: the bundle contains
the project URL and the key, and before the change it contained neither.
`apps/extension/tests/config.test.ts` pins the names and the precedence.

### The harness for the day an account exists

`apps/backend/tests/test_live_auth.py` is written and skipped, with the skip reason
naming the missing variables. Given a real account it answers, in one run: whether
Supabase issues a token (and a refresh token), whether our backend accepts it, whether
the token resolves to a workspace, whether a workspace-scoped read succeeds, whether a
tampered token is refused with 401, and whether a workspace the account does not belong
to is refused with 403 without disclosing that it exists. A write is behind
`TEAMOS_LIVE_WRITE=1` so that a proof which writes is a deliberate act. The password is
read from the environment and never printed or stored.

Until then this module contributes nothing but a clear statement of the gap, which is
the point: P0-1 and P0-2 are BLOCKED on a real user, not on anything else.

### Still unproven

No test here proves that Supabase issues a token our verifier accepts, because that
needs a real account. Sign-in, token issuance, workspace resolution from a real `sub`,
and the extension carrying a real session end to end remain unverified. That is the
whole auth half of P0-1 and P0-2, and it stays BLOCKED until a user exists.

Backend suite: 95 passed, 0 skipped.

## Baseline, 14 December 2026 00:47 IST

Recorded before any change under the master engineering directive, at commit `3e11d2a`
with the config typecheck fix below applied.

| Suite | Command | Result |
| --- | --- | --- |
| Backend | `python3 -m pytest -q` (with `TEAMOS_SUPABASE_URL` set) | 95 passed, 6 skipped |
| Landing | `npx vitest run` | 33 passed |
| Extension | `npx vitest run` | 21 passed, 3 skipped |
| Landing typecheck | `npx tsc --noEmit` | clean |
| Extension typecheck | `npx tsc --noEmit` | clean after this fix; it failed before |
| Landing build | `npm run build` | exit 0 |
| Extension build | `plasmo build` with the project URL and publishable key | exit 0, key inlined once in the side panel bundle |
| Live site | `GET https://teamos-landing.vercel.app/` | 200 in 0.11s |

The six backend skips are `tests/test_live_auth.py`, which needs a real account and
says so in the skip reason. The three extension skips are the live Supabase tests, which
need `SUPABASE_URL` and the client key in the environment.

**Typecheck fix in this pass.** `packages/config/src/index.ts` referenced `process`
without any Node types available to the extension, so `tsc --noEmit` failed on that
module before this change. It now declares the one thing it uses, which esbuild replaces
at build time anyway; the extension typechecks clean and the build still inlines the
project URL and key.

**Live deployment is behind the repository.** The newest Vercel deployment is
`e5eeae8`; the site answers 200 and sends `Strict-Transport-Security`, but not the
Content-Security-Policy, `X-Frame-Options`, `Referrer-Policy` or `Permissions-Policy`
that `landing/vercel.json` now defines. The account is at its daily deployment cap, so
five landing commits are committed and undeployed.

## Persistence to Postgres

`app/db/session.py` and `app/db/persistence.py` add write-through persistence. The
in-memory store remains the working set and the default when `TEAMOS_DATABASE_URL` is
unset; with a database configured, every mutation is also written to Postgres and the
store is loaded from it at startup.

`tests/test_persistence_postgres.py` (3 tests) runs against a real Postgres, started
through `pgserver` when no database is configured:

| Check | Result |
| --- | --- |
| Create a workspace, a task and a share through the API, then clear the store and reload | all three present, membership role `owner` intact |
| A second interpreter loading the same database | sees the workspace and the task, which is what a restart is |
| No `TEAMOS_DATABASE_URL` | every persistence call is a no-op and the store is untouched |

Backend suite: 98 passed, 6 skipped (the live-auth harness). The skipped tests are named
in the output with the missing variables.

**Not claimed:** reads still come from the in-memory copy, so this is correct for one API
instance and not for several. That is recorded in ROADMAP.md with the next step.

## First sign-in provisioning

A Supabase account can exist before anyone invites it. Without provisioning it
authenticates and then resolves to no workspace, which is the gap that made "reliable
authentication" unprovable. `app/core/auth.py` now creates a workspace, with the account
as owner, when a signed-in caller has no membership.

Default and switch, both tested: on in supabase mode, off in local mode where the demo
seed is the point, and either way settable with `TEAMOS_AUTO_PROVISION=0|1`.

`tests/test_provisioning.py` (6 tests): a first sign-in gets a workspace and an owner
membership plus a member row; the same account does not get a second one; provisioning can
be turned off, which returns the existing 403; local mode does not provision by default;
supabase mode does; and an existing member is never re-provisioned.

Backend suite: 104 passed, 6 skipped.

## Synchronisation and offline, in the real extension

Two side panels loaded from the unpacked Plasmo build in Chromium, one local backend, run
by `sync-test.js`. This is the extension itself, not a page that imitates it.

| Step | Result |
| --- | --- |
| Share typed into panel A | appeared in panel B in 270 to 276ms across runs, no manual reload, through the socket event |
| Backend stopped, then a share typed into panel A | panel showed "Saved locally. It will send when the backend is reachable again." with "1 share waiting to send" and a "Retry now" action |
| Backend restarted, panel reloaded | the queued share flushed and appeared in the feed |

Screenshots: the offline state with the queue notice, and the second panel showing the item
that the first panel shared.

What this does not prove: the same two panels against a Supabase-authenticated session,
which needs the harness account, and a multi-instance backend, where the socket fan-out
would need a shared pub/sub layer. Both are recorded rather than implied.

## What is not tested

- No unit tests for the extension components; there is no runner configured in `apps/extension`.
- The AI research path is untested end to end because no model key is configured.
- Persistence across a restart is not tested because there is no persistent store to test.
- Supabase token verification is untested against a real Supabase project; only the local mode has
  been exercised end to end. The JWKS path is covered by code, not by a live token.
- Offline share queueing is not implemented, so there is nothing to test.
- No load, soak or concurrency testing has been done.
