# TeamOS readiness

This project owns its own row. The master readiness table is compiled from these rows by
the coordinating agent; nothing here is copied into a master table by hand.

| Project | P0 | P1 | P2 | API | Security | Responsive | Tests | Deployment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TeamOS | IMPLEMENTING (P0-1 BLOCKED on a harness account) | NOT STARTED | NOT STARTED | 22 REST routes plus one authenticated WebSocket, inventoried in API_INVENTORY.md; every workspace route authorises against a membership | Code and test review, not a penetration test: token verification against the project's published keys, RLS with anon revoked at the privilege layer, signed attachment URLs, no service-role key anywhere in the build | Twelve viewports 320x568 to 1920x1080 rendered with zero horizontal overflow; extension panel verified at 430, 380 and 340px; sticky-header overlap and hero framing checked by script | Backend 104 passed 6 skipped, landing 33 passed, extension 21 passed 3 skipped; skips are named with the reason in TEST_REPORT.md | Landing live at https://teamos-landing.vercel.app but serving an older commit (`e5eeae8`) because the account-wide Vercel cap is exhausted; extension unpublished, loaded unpacked from a local build |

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
