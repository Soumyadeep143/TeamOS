# Security review

Scope: the TeamOS backend, the extension's session handling and the attachment path. Reviewed on
13 December 2026 against commit `6357850` plus the authentication work in this pass.

This is a code and test review, not a penetration test. No third party assessed this system, no
automated scanner was run against a deployed instance, and no claim of one is made.

## What was implemented in this pass

| Control | Implementation | Evidence |
| --- | --- | --- |
| Token verification | `app/core/security.py`: signature, audience `authenticated`, expiry. Supabase via JWKS, local via HS256 | 6 tests: missing, garbage, wrong secret, wrong audience, expired, valid |
| Identity from token | `get_principal` returns the subject; no route accepts a user id from the body | `test_identity_endpoint_lists_only_the_callers_workspaces` |
| Workspace authorisation | `get_workspace` requires membership on every workspace route | 5 tests: feed, tasks, members, search, workspace read |
| Role checks | Member may edit own presence; admin/owner required for others; author or admin may delete a share | 4 tests: own presence, other member denied, owner allowed, delete denied/allowed |
| No id disclosure | Non-membership is 403 whether or not the workspace exists | `test_workspace_ids_are_not_disclosed_to_outsiders` |
| Socket authorisation | Token in query, verified before accept, membership required | 3 tests: no token, non-member, valid member |
| Room isolation | `broadcast_all(workspace_id, ...)` sends to one room only | `test_broadcast_does_not_cross_workspaces` |
| CORS | Explicit method and header allowlist, `allow_credentials=False` because auth is a bearer header, not a cookie | `app/main.py` |
| Security headers | `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Cache-Control: no-store` | middleware in `app/main.py` |
| Attachment validation | MIME allowlist, 2 MB cap, base64 validation, 0600 on disk | 3 tests: unsupported type 415, oversized 413, mode check |
| Attachment access | Signed URL bound to id, workspace and expiry; constant-time comparison | 4 tests: valid, tampered, wrong workspace, expired |
| Attachment retention | Seven day TTL, sweep at start-up and on demand, delete on share delete | 3 tests incl. file gone from disk |
| Dev token exposure | Local mode only, loopback clients only, 404 in Supabase mode | 2 tests |
| Offline share queue | A share that cannot reach the backend is queued in `chrome.storage.local` with an attempt count and replayed oldest first; a 4xx is treated as a refusal and is never queued | 8 tests in `apps/extension/tests/offline-queue.test.ts` |
| Panel sign-in | Supabase password grant straight to Supabase Auth; the extension stores only the returned tokens, never the password | Code path complete; no Supabase project exists to exercise it |
| Session refresh | A stored refresh token is exchanged before the access token expires; failure falls back to a fresh sign-in | Code path complete, same blocker |

## Landing site hardening

The landing page is the only TeamOS surface that is public today, so its headers are in scope for
this review. `landing/vercel.json` now sends them; the values below were exercised by serving the
production build through a local server that replays the same headers.

| Control | Implementation | Evidence |
| --- | --- | --- |
| Content-Security-Policy | `default-src 'self'`, `script-src 'self'`, `style-src 'self'`, `font-src 'self'`, `img-src 'self' data:`, `connect-src 'self'`, `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'none'`, `object-src 'none'` | Zero `securitypolicyviolation` events and zero console errors at 390x844 and 1366x768, with the demo driven through duplicate detection, share, and a checklist toggle |
| No third-party origin | Inter and JetBrains Mono are self-hosted woff2 (latin subset, variable weight files) under `landing/public/fonts`; the Google Fonts stylesheet and the inline `onload` handler that used to swap `media` are gone | Built `dist/index.html` and CSS contain no `fonts.googleapis` or `fonts.gstatic` reference |
| Framing and transport | `X-Frame-Options: DENY` with `frame-ancestors 'none'`, `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Content-Type-Options: nosniff` | Header replay, see `DEPLOYMENT_REPORT.md` |
| Permissions | `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()` | Header replay |
| Asset caching | Hashed `/assets/*` immutable for a year, `/shots/*` a day, `/fonts/*` a year | `landing/vercel.json` |

A strict `style-src 'self'` with no `'unsafe-inline'` was tested: React applies its inline style
objects through CSSOM, so the page renders pixel-identically (same screenshot hash) and reports no
violations. That is the policy shipped.

**State of these headers:** they are in the repository and verified against a local replay of the
build. Vercel has not deployed them yet, because the account is at its daily deployment cap; the
live site still answers without them until the next build lands. Nothing in this table should be
read as a claim about the live host until `DEPLOYMENT_REPORT.md` shows a deployment carrying it.

## Row level security, and what an unauthenticated caller can reach

Supabase's default privileges granted `anon` full insert, update, delete and select on
every table in `public`. With the anon key shipping inside the extension bundle, one
policy mistake would have exposed workspace data to a caller with no account at all.

The migration now grants DML to `authenticated` only, revokes everything from `anon` on
every table in `public`, and revokes it again on the default privileges so future
tables stay closed. A later migration must not add an anon grant.

`tests/test_rls_postgres.py` proves the layer order on a real Postgres: anon is refused
on all four verbs for all seven tables by privilege, before any policy is consulted;
a member of workspace A sees only A's rows; an insert into B is refused with "new row
violates row-level security policy"; and with no identity set, nothing is visible.
Reinstating the old USING clause on the INSERT policy makes that module fail with
"only WITH CHECK expression allowed for INSERT", so the check has been seen to catch
the defect it was written for.

Not proven, and not claimed: anything that involves a real access token. Sign-in,
token issuance, the backend verifying a Supabase token against the project's JWKS, and
the extension end to end are still unexercised because there is no real user yet.

## Token verification

The Supabase path fetches the project's JWKS and verifies against the key that matches
the token's kid. Two properties are now tested rather than assumed:

- **The project decides the algorithm, not the token.** Previously an HS256 token was
  verified with the legacy shared secret whenever that secret was configured, even for a
  project publishing asymmetric keys. The verifier now reads the published keys first:
  keys present means asymmetric algorithms only; no keys means the legacy HS256 secret;
  a JWKS fetch failure fails closed.
- **A malformed bearer value is a 401.** It used to escape the JWKS path as a 500.

Against the real project, `tests/test_supabase_project.py` confirms the published key
(one ES256 P-256 key), that a token forged with our own key under the published kid is
refused, that an HS256 token is refused, and that a garbage token is refused. What is
still unproven is that Supabase issues a token we accept, which needs a real account.

## Findings that remain open

| Severity | Finding | Why it is still open |
| --- | --- | --- |
| High | No persistent authorisation store. Memberships live in memory, so a restart resets every role to the seeded demo state | Postgres is P1; the schema is designed but not implemented |
| High | `TEAMOS_AUTH_MODE` defaults to `local`. A deployment that forgets to set `supabase` runs with development tokens for loopback clients | Startup logs a warning; a hard fail-closed default would be better and is listed in ROADMAP P1 |
| Medium | No rate limiting on any route, including `/auth/dev-token` | Needs a limiter and a decision on the store |
| Medium | No audit log for membership, deletion or role changes | P1 |
| Medium | Attachments live on the host filesystem, not an object store; a multi-instance deployment would serve 404s | Needs an object store |
| Medium | No encryption at rest for attachment bytes beyond the host's disk | Needs a KMS or an encrypted object store |
| Low | `TEAMOS_JWT_SECRET` falls back to a development default if unset | Logged at start-up; the fallback keeps a clone runnable |
| Low | Supabase sign-in from the panel is not built, so no real account flow has been exercised | Blocked on a Supabase project |
| Informational | Presence sends the active tab's title and URL to the backend | Documented in the extension README; the user is the one sharing |

The eight findings above are the open list from the authentication pass. Two more were added by the
offline-queue and sign-in work, for ten open findings in total:

| Severity | Finding | Why it is still open |
| --- | --- | --- |
| Medium | The panel uses the Supabase password grant, so a password is typed into an extension panel | Works, but an OAuth provider or a magic link removes password handling from the extension entirely; recorded in ROADMAP.md as the preferred path |
| Low | The offline queue holds share payloads (title, URL, selected text) in `chrome.storage.local` until they are delivered | Local plaintext storage in a per-profile store. Bounded by the queue draining on the next successful send, and visible to anything with access to the browser profile |

## Threats considered and dismissed

- **CSRF**: authentication is a bearer header with no cookie, so a cross-site form post cannot carry
  credentials. CORS credentials are off for the same reason.
- **Token theft from the extension bundle**: no token is bundled. A token lives in memory and
  `chrome.storage.local`, which is per-profile.
- **Signed URL sharing**: the URL is bearer-equivalent for five minutes. That is the deliberate
  trade for `<img>` support; the TTL is configurable and the signature is workspace-bound.

## How to re-run the evidence

```bash
cd apps/backend
TEAMOS_AUTH_MODE=local python3 -m pytest -q     # 70 passed, 1 skipped
```

The authorisation tests are in `tests/test_auth.py`, the attachment tests in `tests/test_storage.py`,
and the pre-existing behaviour tests in `tests/test_main.py` (all preserved, all now authenticated).

## Fail-closed configuration, 14 December 2026

**Closed: a deployment could serve forgeable tokens with no configuration.** The auth mode defaulted
to `local`, which signs HS256 tokens with a secret committed to this repository, and the verifier
accepted them from any client. The loopback restriction on `/auth/dev-token` limited who could be
handed a token, not who could present a forged one.

Now `TEAMOS_ENV=production` refuses to start when the auth mode is unset, when it is `local`, or when
supabase mode has neither a project URL nor a legacy project secret (`app/core/config_guard.py`,
nine tests). Development behaviour is unchanged, so a clone still runs with no configuration.

**Added: rate limiting on the endpoint that mints identities.** `/auth/dev-token` accepts twenty
requests a minute per client and answers 429 with `Retry-After` beyond that (`app/core/rate_limit.py`,
four tests). Per process, not per cluster, and stated as such.

**Still open, with severity:** the audit log for membership changes and deletions does not exist
(medium, tracked as P1 item 9); reads come from the in-memory copy loaded at start-up, so the API
assumes one instance (medium, P1 item 6); the rate limiter does not survive multiple workers (low,
documented above).

## The committed signing secret, 14 December 2026

The default local signing secret is in this repository, so it is in the git history and will stay
there. The question is whether that still needs a rotation and a history rewrite. It does not, and
the reasoning is:

- **It is dev-only by construction.** The secret exists so a clone can run with no configuration. It
  is the same secret for every clone, which is what makes it a development convenience rather than a
  credential.
- **Production refuses to run with it.** `TEAMOS_ENV=production` will not start in local auth mode at
  all, and will not start with this secret even if someone sets local mode deliberately
  (`app/core/config_guard.py`, tested).
- **It cannot authenticate anything that matters even when the deployment forgot to declare itself.**
  This is the part that was missing until today. A deployment that never set `TEAMOS_ENV` looks
  exactly like a clone, so it would have run in local mode and accepted tokens signed with the public
  secret from any client. Now, whenever the built-in secret is in use, only a loopback client is
  believed (`app/core/auth.py`, three tests, including a remote client refused and the same token
  accepted from this machine).

So no rotation is required: the secret cannot authenticate a request that crossed a network. The
residual is that a local clone trusts itself, which is the intended behaviour.

**Added: an audit log for membership changes and deletions.** `membership.created` on first sign-in
and `context.deleted` with actor, role, kind and attachments removed, readable at `GET /audit/` by
owner or admin only and scoped to the caller's workspace (six tests, including a plain member
refused and a second workspace's records invisible). The log is a bounded in-memory ring per
process, so it survives the request and not a restart; persistence belongs with the Postgres work.

## Attachments are encrypted at rest, 14 December 2026

The filesystem was never a trust boundary: a disk image, a backup, a mounted volume or a shell on the
host reads files without going through this service. Attachment bytes are now encrypted with AES-GCM
under a key derived from `TEAMOS_STORAGE_KEY`, with a fresh random nonce per file and the file's own
header as associated data, so a blob cannot be moved between attachments or altered without the read
failing rather than returning different bytes.

Two refusals are deliberate and tested: a file written before encryption existed is not served, and a
file written under a different key fails with a clear message instead of returning garbage. Production
now refuses to start without `TEAMOS_STORAGE_KEY`, because a key derived from the public repository
secret is not encryption.

**Still open:** object storage rather than the host filesystem (needs a bucket and a credential the
owner creates); key rotation, which today means re-encrypting existing files and is not implemented;
and the audit log's own durability.

## A workspace id was a credential, 14 December 2026

**Closed, and it was the most serious finding of the night.** `POST /workspace/join` took the
invite code, used it directly as the workspace id, and added the caller as a member of any
workspace whose id they knew. Workspace ids appear in URLs, log lines, audit records and the
extension's own headers, so in practice any member of any workspace could put another account
inside it and read everything: the feed, the tasks, the members, the search results.

Invitations are now random tokens carrying a role, an expiry and a use count. Only an owner or
an admin of that workspace can mint one, `owner` cannot be invited into existence, the token is
returned once to the person who minted it and never echoed by the list route, and a revoked,
expired or exhausted token is refused with a distinct answer. Ten tests, and the first is the
control: joining with a workspace id is refused and the caller is not a member afterwards.

**Still open:** invitations live in the in-memory store, so they do not survive a restart, and
there is no invitation email or link delivery — the token is handed to the inviter to pass on.

## Comments, 14 December 2026

The `comments` table arrived after the RLS migration, and the coverage test caught it before the
merge: `test_every_workspace_table_is_covered` compares every mapped table against the tables some
migration gives policies to, so a new table with no policies fails the suite. `0005` adds them:
members read, the author writes as themselves, the author or an admin updates and deletes, and
`anon` is revoked from the table the same way it is from every other.

The API also filters by the comment's own `workspace_id` rather than joining through its task,
which is the pattern that keeps a scoping mistake from leaking a discussion across workspaces. Nine
tests cover it, including a comment on another workspace's task and a plain member trying to delete
someone else's comment.

## Per-resource visibility, 14 December 2026

Sharing defaulted to the whole workspace and there was no way to narrow it, so a note meant for
yourself was readable by every member the moment it existed. Items now carry `visibility`:
`workspace` (the default, and what every existing item is) or `private`, which means the author and
workspace admins.

Two decisions worth recording. The filter lives in the read paths, feed and search, rather than in
each route, so a new read has one place to get it right. And an item whose visibility was never
recorded is treated as private, not workspace: the failure mode of a missing value should be that
nothing leaks.

Eight tests, including a private item invisible in both feed and search to another member, visible
to an admin, an author toggling it both ways, another member refused the change, and an unknown
value refused by the schema.

## Saved collections, 14 December 2026

Saved items are the narrowest policies in the schema: a member reads, inserts and deletes only their
own rows, and an admin has no business reading another person's collection. The coverage test
demanded the policies before the table could ship, and the real-Postgres suite then caught something
the SQLite run could not: the migration's revision id was longer than Alembic's 32-character version
column, so the chain failed on Postgres and passed on SQLite. Shortened, and the chain applies.

Saving an item the caller cannot see is refused, so a collection cannot become a way around the
visibility rule added earlier tonight.

## API keys, 14 December 2026

A key belongs to a workspace with its creator recorded, and only a SHA-256 hash of the secret is
stored: a leaked row gives a prefix and a hash, not a credential. The plaintext is returned once and
never appears in a log, an audit record or a list response.

Three properties worth naming because they are what goes wrong elsewhere:

- **The workspace comes from the key, not from the request.** A key presented with another
  workspace's id is refused, with the same message whether that workspace exists, so ids are not
  confirmed by a key.
- **Writes need the write scope, checked at one choke point** on the request method rather than in
  each route, and a key can never mint another key, so a leaked key cannot escalate.
- **An orphaned key degrades to read-only.** If the person who minted it has left the workspace, the
  key still reads and every write is refused with the read-only message rather than a membership
  error. Deleting the key instead would break integrations silently; this way the first write fails
  loudly and the fix is a new key.

Rate limiting is 120 requests a minute **per key, per worker**. That is a documented approximation,
not a global limit: four workers allow four times as much. Counting in the database would be exact
and would put a write on every read, which is the worse trade at this size.

Migration `0010` gives the table admin-only row level security and revokes `anon`; the coverage test
refused to let it ship without that. Eleven tests, including the orphaned-key degradation.

## Webhooks, 14 December 2026

Endpoints are admin-only and workspace-scoped, and the URL must be https or http on localhost for
development: a webhook that posts a workspace's activity over plain http to a remote host is a
disclosure, not a convenience.

The signing secret is the one thing stored in plaintext, because it has to be readable in order to
sign a request. That is why the table's row level security is admin-only, and why the secret is shown
once at creation and never returned by the list route. Receivers verify
`X-TeamOS-Signature: sha256=<hmac of the raw body>` with the shared secret.

Deliveries carry the event name, a delivery id and the signature, so a receiver can deduplicate by id
and reject a replayed body by signature.

The failure policy, which is the part that goes wrong elsewhere:

- a 2xx is delivered;
- a 4xx other than 429 is a refusal and is **not** retried, because the endpoint said no and
  repeating the request will not change its mind;
- a 429, a 5xx or a network error is retried at 0s, 1m, 5m, 30m, 2h and 6h, then failed for good, so
  every delivery reaches a terminal state and nothing queues forever;
- an endpoint that fails ten deliveries in a row is disabled automatically, audited as
  `webhook.auto_disabled`, and stays disabled until an admin turns it back on.

Silence is the failure mode this is built against: a webhook that stopped arriving is otherwise
indistinguishable from one that was never configured.

A signing secret is a bearer credential in the receiver's hands as well as ours, so after a
disclosure the only remedy is a new one. `POST /workspace/{id}/webhooks/{endpoint_id}/rotate`
replaces it and returns the new secret once; the old secret stops verifying immediately. Rotation is
separate from revocation because the receiver usually keeps working: they swap the secret and carry
on. Every attempt is recorded with its status,
attempt count and last error, and the delivery log is readable by an admin.
