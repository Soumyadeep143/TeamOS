# TeamOS API inventory

Traced on 13 December 2026 by calling every route on a running `uvicorn app.main:app` and by
checking which SDK function each panel component calls. A route that exists but is never called
by the UI is marked as such, and a UI control with no route behind it is marked as such too.

| Feature | Endpoint | Backend implementation | Frontend integration | Status |
| --- | --- | --- | --- | --- |
| Health | `GET /` | `app/main.py`, returns status, version and auth mode | none (used by checks) | PASS |
| Identity | `GET /auth/me` | `app/api/auth.py`, resolves the token subject and their workspaces | `ensureSession()` in the panel | PASS |
| Development token | `POST /auth/dev-token` | Local mode only, loopback clients only | `apps/extension/src/session.ts` | PASS |
| Auth config | `GET /auth/config` | Reports the mode, never a secret | none | PASS |
| Attachment delivery | `GET /storage/{id}?ws&exp&sig` | Signed URL, HMAC over id, workspace and expiry | `<img src>` in the panel feed | PASS |
| Create workspace | `POST /workspace/create` | `workspace_service` | `createWorkspace` in SDK, no panel control | PASS, unused by UI |
| Join workspace | `POST /workspace/join` | `workspace_service` | `joinWorkspace` in SDK, no panel control | PASS, unused by UI |
| Read workspace | `GET /workspace/{id}` | `workspace_service` | `getWorkspace` in `Dashboard.tsx` | PASS |
| Workspace members | `GET /workspace/{id}/members` | `workspace_service` | `getWorkspaceMembers` in SDK, panel uses `/member/` instead | PASS, unused by UI |
| List members and presence | `GET /member/` | `members` router over `MemoryStore` | `listMembers` in `Dashboard.tsx`, `Team.tsx` | PASS |
| Update presence | `PATCH /member/{id}` | members router, validates status enum | `updateMemberPresence` from the background worker | PASS |
| Share context | `POST /context/share` | `context_service.share_context` plus duplicate pre-check | `shareContext` in `Feed.tsx` and the context menu handler | PASS |
| Context feed | `GET /context/feed` | `context_service` | `getContextFeed` in `Dashboard.tsx`, `Feed.tsx` | PASS |
| Search context | `GET /context/search` | `context_service` | `searchContext` in `Search.tsx` | PASS |
| Duplicate detection | inside `POST /context/share` | `duplicate_service` then `hydra_service.find_similar` at 0.8 | surfaced as a `DUPLICATE_FOUND` socket event and a notification | PASS, non-blocking by design |
| List tasks | `GET /task/` | `task_service` | `listTasks` in `Tasks.tsx` | PASS |
| Create task | `POST /task/` | `task_service`, recomputes progress | `createTask` in `Tasks.tsx` | PASS |
| Update task | `PATCH /task/{id}` | `task_service` | `updateTask` in `Tasks.tsx` | PASS |
| Progress summary | `GET /progress/` | `progress_service`, checklist roll-up | `getProgress` in `Dashboard.tsx`, `Tasks.tsx` | PASS |
| Timeline | `GET /timeline/` | `timeline_service` | `getTimeline` in `Timeline.tsx` | PASS |
| Notifications | `GET /notification/` | `notification_service` | `listNotifications` in SDK | PASS, no panel tab |
| Mark notification read | `POST /notification/{id}/read` | `notification_service` | `markNotificationRead` in SDK | PASS, no panel control |
| Knowledge graph | `POST /ai/knowledge-graph` | `graph_service` over `hydra_service` graph | `getKnowledgeGraph` in `Knowledge.tsx` | PASS |
| AI research run | `POST /ai/run` | `ai_engine_client` to `apps/ai-engine` | `runAI` in `AI.tsx` | BLOCKED without a model key |
| Browser status | `GET /browser/status` | `browser_service`, returns a placeholder string | not called by the panel | MISSING |
| Delete context | `DELETE /context/{id}` | Author or workspace admin; deletes the attachment file too | `deleteContext` in SDK | PASS |
| Live events | `WS /ws/{workspace_id}?token=` | `manager.broadcast_all(workspace_id, ...)`, token verified, membership required | `useWorkspaceSocket` hook with reconnect and resync | PASS |

## Per-feature checks

| Check | Result |
| --- | --- |
| Request validation | Empty titles and invalid status values return 422 from Pydantic |
| Response schema | Every route returns a typed Pydantic model; the SDK types mirror them in `packages/types` |
| Loading states | Dashboard and Feed show a loading line while the first fetch is in flight |
| Empty states | Feed shows "No shared knowledge yet"; the landing demo has its own empty state |
| Error states | Fetch failures log to the console and leave the previous data on screen. No user-facing error surface | 
| Timeouts | `fetch` has no timeout or abort. A hung backend leaves the panel waiting |
| Authentication | Every route above requires a bearer token; the SDK attaches it and the workspace header automatically |
| Retries | None. The socket reconnects, REST calls do not |

## Audit log, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| GET | `/audit/` | owner or admin in the workspace | Newest first, `limit` up to 500, optional `action` filter. Records are scoped to the caller's workspace |

That makes 23 REST routes. The log records `membership.created` when a first sign-in provisions a
workspace, and `context.deleted` with the actor, role, item kind and number of attachments removed.
Records live in a bounded in-memory ring per process; persistence belongs with the Postgres work and
is not claimed here.

## Invitations, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| POST | `/workspace/{workspace_id}/invites` | owner or admin in that workspace | Mints a token with a role (member or admin), an expiry and a use count. The token is returned once |
| GET | `/workspace/{workspace_id}/invites` | owner or admin in that workspace | Lists invitations without their tokens: role, uses, expiry, revoked, who accepted |
| DELETE | `/workspace/{workspace_id}/invites/{invite_code}` | owner or admin in that workspace | Revokes; the token is then refused with 410 |
| POST | `/workspace/join` | authenticated | Now takes an invitation token. A workspace id is refused; it used to be the way in |

That makes 26 REST routes. A workspace id is no longer a credential anywhere in the API.

`POST /task/` and `PATCH /task/{task_id}` accept `due_date` as `YYYY-MM-DD`, or an empty string
to clear it, and reject a date that is not a real calendar day. Every task response carries
`due_date` and a computed `overdue` flag; `overdue` is derived, never stored.

## Comments and activity, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| GET | `/task/{task_id}/comments` | any member of the workspace | Oldest first. A task in another workspace answers 404 |
| POST | `/task/{task_id}/comments` | any member of the workspace | Body 1 to 2000 characters, whitespace only refused, broadcasts `COMMENT_CREATED` |
| DELETE | `/comment/{comment_id}` | the author, or an admin or owner | 403 for another plain member |
| GET | `/activity/` | any member of the workspace | The workspace history, newest first, up to 500 records |

That makes 30 REST routes. Comments carry their own `workspace_id` rather than being reached
through their task, so authorisation filters on the row itself; migration `0004` creates the
table and `0005` gives it the same row level security as every other workspace table, with
`anon` revoked.

## Per-resource visibility, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| PATCH | `/context/{context_id}/visibility` | the author, or an admin or owner | Body `{"visibility": "workspace" | "private"}`. Audited as `context.visibility_changed` and broadcast |

`POST /context/share` accepts `visibility` (default `workspace`). The feed and the search filter on
it for the caller, so a private item never reaches a member who cannot see it. Migration `0006`
adds the column with a server default of `workspace`, so existing rows behave exactly as before.

That makes 31 REST routes.

## Workspace settings, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| PATCH | `/workspace/{workspace_id}` | owner or admin in that workspace | Renames or re-describes the workspace. Audited as `workspace.updated` with the fields that changed, and broadcast as `WORKSPACE_UPDATED` |

That makes 32 REST routes.

## Saved collections, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| GET | `/saved/` | any member | The caller's own saved items, grouped by label, newest first, with the items resolved and screenshots signed |
| POST | `/saved/{context_id}` | any member | Body `{"label": "Q1 research"}`, or no label for Unsorted. Re-saving moves the item between collections rather than duplicating it |
| DELETE | `/saved/{context_id}` | any member | Removes it from the caller's collection |

A saved item belongs to one member, not the workspace: every read filters on the owner, so a
collection is not a shared resource. Saving an item you cannot see is refused, so a collection
cannot be used to read past a visibility rule. Migration `0007` creates the table.

That makes 35 REST routes.

## API keys, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| POST | `/workspace/{workspace_id}/api-keys` | owner or admin in that workspace | Body `{"name", "scopes": ["read"|"write"]}`. Returns the secret once; only its hash is stored. Audited |
| GET | `/workspace/{workspace_id}/api-keys` | owner or admin | Key id, name, prefix, scopes, creator, created, last used, revoked. Never the secret or the hash |
| DELETE | `/workspace/{workspace_id}/api-keys/{key_id}` | owner or admin | Revokes by timestamp; the record survives. Audited |

A key is presented as `Authorization: Bearer tk_<prefix>_<secret>` and resolves inside the same auth
path as a token, so every existing route authorises a key the same way it authorises a person. The
workspace is fixed by the key rather than by `X-Workspace-Id`. Writes require the `write` scope; a key
whose creator has left the workspace is read-only. Rate limit 120 requests a minute per key per worker.

That makes 38 REST routes.

## Webhooks, added 14 December 2026

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| POST | `/workspace/{workspace_id}/webhooks` | owner or admin | Body `{"url", "events": [...], "kind"}`. `kind` is `signed` (default) or `slack`. Returns the signing secret once for a signed endpoint, and `null` for Slack. https only, or http on localhost |
| GET | `/workspace/{workspace_id}/webhooks` | owner or admin | Endpoints without their secrets |
| PATCH | `/workspace/{workspace_id}/webhooks/{endpoint_id}` | owner or admin | Body `{"active": bool}`, which is also how an auto-disabled endpoint is turned back on |
| DELETE | `/workspace/{workspace_id}/webhooks/{endpoint_id}` | owner or admin | Removes the endpoint and its deliveries |
| POST | `/workspace/{workspace_id}/webhooks/{endpoint_id}/rotate` | owner or admin | Replaces the signing secret, returns it once, and the old one stops verifying immediately. Audited. Refused with 400 for a Slack destination, which has no secret to rotate |
| GET | `/workspace/{workspace_id}/webhooks/deliveries` | owner or admin | Newest first, optional `endpoint_id`, up to 200 |

Events: `context.shared`, `context.deleted`, `comment.created`, `task.created`, `task.completed`,
`workspace.updated`, `invite.accepted`. Each delivery is a POST with `X-TeamOS-Event`,
`X-TeamOS-Delivery` and `X-TeamOS-Signature: sha256=<hmac>`. Retries: 0s, 1m, 5m, 30m, 2h, 6h, then
failed; a 4xx other than 429 fails immediately; ten consecutive failures disable the endpoint.

A `kind: "slack"` destination posts Slack's message object (`{"text": "..."}`) to a Slack incoming
webhook URL instead of the signed envelope, so a channel gets the same retries, the same terminal
dead state and the same delivery log. It carries no signature, because Slack authenticates the URL
itself, and it is refused unless the URL is `https://hooks.slack.com/...` (or localhost for a local
receiver). Titles are escaped before they are sent, so a task called `<!channel>` is text in Slack
rather than a mention.

That makes 44 REST routes.
