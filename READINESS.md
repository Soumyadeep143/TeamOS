# TeamOS readiness

This project owns its own row. The master readiness table is compiled from these rows by
the coordinating agent; nothing here is copied into a master table by hand.

| Project | P0 | P1 | P2 | API | Security | Responsive | Tests | Deployment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TeamOS | TESTING (item 9 done: fail-closed guard, loopback rule, dev-token rate limit, audit log; the log does not yet persist) | NOT STARTED | NOT STARTED | 26 REST routes plus one authenticated WebSocket, inventoried in API_INVENTORY.md; every workspace route authorises against a membership | Code and test review, not a penetration test: token verification against the project's published keys, RLS with anon revoked at the privilege layer, signed attachment URLs, no service-role key anywhere in the build. Production refuses to start with a forgeable configuration (`TEAMOS_ENV=production` plus an explicit non-local auth mode), `/auth/dev-token` is rate limited, and the extension now carries four permissions with no content script. Extension footprint measured in the running build: four permissions (`sidePanel`, `storage`, `contextMenus`, `notifications`), no content script, no web accessible resources, unused `scripting` and `tabs` removed with presence retested after each, broken notification icon fixed, presence sends the domain only and is proven to reach the backend | Twelve viewports 320x568 to 1920x1080 rendered with zero horizontal overflow; extension panel verified at 430, 380 and 340px; sticky-header overlap and hero framing checked by script | Backend 152 passed 6 skipped, 1 xfailed (multi-instance reads, documented red test), landing 33 passed, extension 45 passed 3 skipped; skips are named with the reason in TEST_REPORT.md | Deployment cause verified, not inferred: every push produces a GitHub commit status from the Vercel context, state failure, reading "Deployment rate limited - retry in 24 hours" with target_url `upgradeToPro=build-rate-limit`. A refused build creates no deployment record, which is why the deployment list looked empty for thirteen pushes. Slots do free occasionally, so real commits are pushed normally and a refusal costs nothing. The landing still serves `e5eeae8` (`assets/index-jEVMdbsv.js`, HTTP 200); the extension is unpublished and loaded unpacked |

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
