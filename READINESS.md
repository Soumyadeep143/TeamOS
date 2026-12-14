# TeamOS readiness

This project owns its own row. The master readiness table is compiled from these rows by
the coordinating agent; nothing here is copied into a master table by hand.

| Project | P0 | P1 | P2 | API | Security | Responsive | Tests | Deployment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TeamOS | TESTING (item 9 done: fail-closed guard, loopback rule, dev-token rate limit, audit log; the log does not yet persist) | VERIFIED (all fifteen P1 items done and tested: workspace creation, invitations with expiring tokens, roles, projects and sprints, assignment, due dates, comments and activity, search, notifications, saved collections, progress, settings, per-resource visibility, duplicate explanations, onboarding) | IMPLEMENTING (developer API and webhook integrations done and tested; Slack as a destination kind done, with an Integrations panel screenshot-verified at 430 and 360; GitHub, calendar and issue references deferred with the reasoning in ROADMAP.md; activity summaries, availability views and AI task organization open) | 35 REST routes plus one authenticated WebSocket, inventoried in API_INVENTORY.md; every workspace route authorises against a membership | Code and test review, not a penetration test: token verification against the project's published keys, RLS with anon revoked at the privilege layer, signed attachment URLs, no service-role key anywhere in the build. Production refuses to start with a forgeable configuration (`TEAMOS_ENV=production` plus an explicit non-local auth mode), `/auth/dev-token` is rate limited, and the extension now carries four permissions with no content script. Extension footprint measured in the running build: four permissions (`sidePanel`, `storage`, `contextMenus`, `notifications`), no content script, no web accessible resources, unused `scripting` and `tabs` removed with presence retested after each, broken notification icon fixed, presence sends the domain only and is proven to reach the backend | Twelve viewports 320x568 to 1920x1080 rendered with zero horizontal overflow; extension panel verified at 430, 380 and 340px; sticky-header overlap and hero framing checked by script | Backend 211 passed 10 skipped, extension 69 passed 3 skipped, landing 33 passed; skips are named with the reason in TEST_REPORT.md | The landing is live at teamos-landing.vercel.app serving 4980cfb, proven by content markers a reader can grep rather than by a local build comparison: the sentence the newest landing commit added is present in the served bundle and the one it replaced is absent. Nothing from tonight is deployed. The batch is on origin at bed6a2a and three further commits are local; every build attempt has been refused with payment_required, more than 100 api-deployments-free-per-day, an account-wide cap shared across the projects. A refusal creates no deployment and spends nothing, so attempts are retried on a wake cadence rather than in a loop. The backend is live at https://teamos-api-5aqu.onrender.com on Render's free plan and answers seven probe checks: online, supabase auth mode, the webhook routes and destination kind field that exist only in tonight's commits, anonymous calls refused with 401, CORS allowing the landing origin, and CORS refusing a foreign one. Three limits belong in this row in these words: there is no database, so the service runs on the in-memory store and loses everything on restart or sleep; the free tier sleeps after inactivity, so the first request after a quiet period takes about a minute; and production refuses local auth mode, so the API only accepts Supabase tokens, which means real sign-in depends on the Supabase harness account that is still outstanding. A deployed API nobody can sign in to is honest progress, not a finished product. The extension is unpublished and loaded unpacked

Updated 14 December 2026. P0 status detail lives in ROADMAP.md and TEST_REPORT.md.

## What each column means here

- **P0** is the directive's P0 list for TeamOS: reliable authentication, workspace
  isolation, member permissions, secure extension-to-backend communication, session
  management, secure document and screenshot storage, deletion and retention, backend
  authorisation on every workspace operation, cross-session synchronisation, and graceful
  offline and reconnection handling. All are implemented and tested except the end-to-end
  proof with a real account.
- **P1** and **P2** are untouched by design until P0 is verified.
- **API** counts the routes in API_INVENTORY.md; the WebSocket verifies the token before
  accept and is scoped to one workspace room.
- **Security** is a code and test review. `SECURITY_REVIEW.md` says so in those words and
  keeps every open finding with its severity.
- **Responsive** is measured, not asserted: `RESPONSIVE_TEST_REPORT.md` records the twelve
  viewports, the touch-target counts and the two scripted checks.
- **Tests** are the numbers from the last full run, with every skip named.
- **Deployment** distinguishes what is live from what is committed. The extension has no
  store listing; the landing site is live but behind the repository.
