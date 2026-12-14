# TeamOS architecture

Written from the code on 13 December 2026. Every path below exists in this repository.

## Components

```
apps/extension        Plasmo 0.90.5, Manifest V3, React 19, TypeScript
  src/background      service worker: tab presence, context menus, screenshot capture
  src/sidepanel       eight tabs: Dashboard, Team, Feed, Tasks, AI, Knowledge, Search, Timeline
  src/session.ts      session bootstrap: chrome.storage.local, local dev token, Supabase (pending)
  src/contents        content script for the in-page toggle
apps/dashboard        Vite + React dashboard over the same API
apps/backend          FastAPI 0.162, Pydantic v2, uvicorn
  app/core/security.py   token verification: local HS256 or Supabase JWKS
  app/core/auth.py       request principal, workspace resolution, role checks
  app/core/store.py      in-memory store, workspace-scoped entities and memberships
  app/api/*              18 routes including /auth, /storage and the WebSocket
  app/services/*         context, task, progress, timeline, notification, duplicate, graph,
                         storage, ai_engine_client
apps/ai-engine        Planner, BrowserAgent, Summarizer (needs a model key)
packages/sdk          typed client: fetch wrapper with auth headers, socket with reconnect
packages/config       API_BASE_URL, WS_BASE_URL
landing               Vite + React marketing site and workspace demonstration
infra/docker          docker-compose: Postgres, Redis, backend (not yet wired to the store)
```

## Request path

1. The side panel calls `ensureSession()` on mount. It reuses a session from
   `chrome.storage.local`, or asks the backend for one in local mode, or reports that the deployment
   needs Supabase sign-in.
2. Every SDK call attaches `Authorization: Bearer <token>` and `X-Workspace-Id: <workspace>`.
3. `get_principal` verifies the token signature, audience (`authenticated`) and expiry, and returns a
   `Principal`. Missing or invalid tokens are 401.
4. `get_workspace` resolves the requested workspace and checks `db.role_for(workspace, user)`. A
   non-member gets 403 regardless of whether the workspace exists.
5. The route handler receives a `WorkspaceContext` (workspace id, principal, role) and the services
   filter every read by that workspace id. No route reads workspace data without this dependency.
6. Mutations broadcast on the workspace's socket room only. `manager.broadcast_all(workspace_id,
   event, data)` delegates to a room-scoped send, so an event cannot cross into another workspace.

## Token verification

`app/core/security.py` supports two modes.

| Mode | Token | Verification |
| --- | --- | --- |
| `local` (default) | HS256 minted by `POST /auth/dev-token`, loopback clients only | shared secret from `TEAMOS_JWT_SECRET`, audience pinned |
| `supabase` | Supabase Auth access token | JWKS from `{TEAMOS_SUPABASE_URL}/auth/v1/.well-known/jwks.json` for RS256/ES256, or `TEAMOS_SUPABASE_JWT_SECRET` for legacy HS256 |

The JWKS document is cached for `TEAMOS_JWKS_TTL_SECONDS` (600 by default) and refreshed on a
missing `kid`. The verifier never reads a claim before the signature check.

## Storage path

A shared screenshot arrives as a data URL in `metadata.screenshot`. `ContextService` pops it,
`StorageService.store_data_url` validates the MIME type against an allowlist and the size against
`TEAMOS_MAX_ATTACHMENT_BYTES` (2 MB default), writes the bytes to `TEAMOS_STORAGE_DIR` with mode 0600,
and stores an attachment record with an expiry of `TEAMOS_ATTACHMENT_TTL_SECONDS` (seven days).

Feed reads replace the id with a signed URL: `/storage/{id}?ws=..&exp=..&sig=..`, where the signature
is an HMAC over id, workspace and expiry using the token secret. Delivery is public but worthless
without a live signature, which is what lets an `<img>` tag load it. `sweep_expired` runs at start-up
and deletes files past their expiry; deleting a share deletes its file immediately.

## Data model

In memory today, but every entity carries what a Postgres schema would need:

| Entity | Key fields |
| --- | --- |
| workspace | workspace_id, name, description, created_at, members[], projects[] |
| membership | workspace_id -> {user_id: role}, roles owner/admin/member |
| member | workspace_id, user_id, display_name, status, current_activity, availability[], progress |
| task | workspace_id, title, assignee, status, progress, checklist[] |
| context | workspace_id, type, title, url, summary, created_by, created_at, metadata |
| notification | workspace_id, type, message, data, read, created_at |
| attachment | attachment_id, workspace_id, context_id, owner_id, mime_type, byte_size, created_at, expires_at, path |

## Failure behaviour

| Failure | What happens |
| --- | --- |
| Backend unreachable or cold | The panel shows a waiting state: attempt number, elapsed seconds, the next retry, a progressbar for assistive tech, and a plain explanation that a free Render instance sleeps after 15 minutes and takes about a minute to wake. It retries on a 2s to 30s backoff and recovers without a reload. Nothing keeps the service warm on purpose |
| Token expired | The next call is 401; the panel refetches a local token on reload |
| Socket drop | Reconnect with exponential backoff (1s to 30s), then `onResync` so the panel refetches |
| Attachment expired | 410 from the signed URL, and the sweep removes the file |
| AI engine missing key | `AI_FAILED` broadcast, the panel logs the failure, the route returns 502 |

## Known architectural debt

1. The store is in memory. Nothing survives a restart, and `docker-compose` Postgres is unused.
2. `apps/ai-engine` is imported in process, so a long research run blocks a worker thread.
3. The panel's styling is inline objects with no shared design system.
4. The landing page and the extension are separate builds of separate packages with no shared tokens.

## Persistence and provisioning

The API keeps its working set in memory and, when `TEAMOS_DATABASE_URL` names a Postgres
database, writes every mutation through to it (`app/db/persistence.py`) and loads the whole
workspace back at startup (`app/db/session.py` owns the engine). Reads still come from the
in-memory copy, so the deployment assumes one API instance; multi-instance consistency
would need reads to go to the database or a pub/sub layer, and that is recorded in
ROADMAP.md rather than implied.

A signed-in account with no membership is given a workspace of its own on first request
(`app/core/auth.py`), through the same workspace service an explicit create uses. It is on
by default in supabase mode, off in local mode, and settable with `TEAMOS_AUTO_PROVISION`.

## Reads with more than one instance, 14 December 2026

The in-memory store is still the API's working set, and every mutation writes through to Postgres.
What changed is the read side: before serving a workspace-scoped read, the service refreshes that
workspace's rows for that one collection from the database (`refresh_tasks`, `refresh_contexts`,
`refresh_comments` in `app/db/persistence.py`). One query per read, scoped to the workspace, not a
full reload.

Without a database the refresh is a no-op, so the database-less default behaves exactly as before,
which is what keeps the test suite and a clone with no configuration honest.

The cost is honest too: a read now costs one extra query. At this size that is the right trade
against a second instance serving a stale snapshot. The next step, if reads ever dominate, is a
pub/sub invalidation or per-query reads instead of a refresh; that is not claimed today.
