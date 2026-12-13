# Test report

Run on 13 December 2026. Commands, output and the exact environment are recorded below.

## Backend: pytest

```
$ cd apps/backend && python3 -m pytest -q
12 passed, 10 warnings in 0.32s
```

Coverage of the suite in `apps/backend/tests/test_main.py`: health, workspace create, workspace
read, workspace not found, join, member list, member update, context share, context feed, context
search, duplicate detection, tasks, progress, timeline and notifications. The fixture resets the
in-memory store between tests, so the order of the suite does not matter.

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

## Extension: browser checks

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

The share check is the important one: it types a URL into the panel's composer, clicks Share to
Feed, and then confirms by calling `GET /context/feed` that the item count went from 1 to 2. The UI
is not faking a success state.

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

## What is not tested

- No unit tests for the extension components; there is no runner configured in `apps/extension`.
- The AI research path is untested end to end because no model key is configured.
- Persistence across a restart is not tested because there is no persistent store to test.
