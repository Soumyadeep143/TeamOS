# TeamOS landing page and product demonstration

The public site for the TeamOS browser extension: what the product does, a working
demonstration of the workspace, screenshots taken from the real extension build, install
steps, and a plain list of what the extension does not do yet.

Live: https://teamos-landing.vercel.app

## What the extension actually does today

The site describes the extension as it exists in this repository, not as it is planned:

- **Side panel with eight tabs**: Home, Team, Feed, Tasks, AI Agent, Graph, Search, Timeline
  (`apps/extension/src/sidepanel/*.tsx`).
- **Presence**: a background worker reads the active tab and reports the title and URL to the
  FastAPI service (`apps/extension/src/background/index.ts`).
- **Shared context feed**: pages, highlights and documents are shared from the panel or from a
  right-click context menu, with a screenshot where the browser allows one.
- **Sprint progress**: checklists roll up to sprint and per-member progress
  (`apps/backend/app/services/progress_service.py`).
- **Duplicate detection**: cosine similarity over word counts, flagged at 0.8
  (`apps/backend/app/services/hydra_service.py`).
- **AI agent tab**: prompt to the backend, log lines streamed back over the WebSocket. The engine
  behind it (`apps/ai-engine`) needs a model key.

The extension is not published to the Chrome Web Store. Installing means building it and loading
the unpacked directory, which is what the Install section says.

## Structure

```
landing/
  index.html                 document shell, meta tags, font preconnect
  src/
    App.tsx                  page composition and hero
    styles.css               design tokens, layout, components (mobile first)
    components/Nav.tsx       sticky nav with a disclosure menu under 900px
    components/Sections.tsx  status band, pillars, features, architecture, gallery, install, limits
    components/DemoWorkspace.tsx  the interactive demonstration
    lib/similarity.ts        duplicate detection, ported from hydra_service.py
    lib/progress.ts          sprint progress, ported from progress_service.py
    lib/feed.ts              feed operations: sort, add, merge, filter
    lib/useReveal.ts         IntersectionObserver reveal, respects reduced motion
    data/demo.ts             sample workspace used by the demonstration
  public/shots/              real screenshots of the extension build
  tests/                     vitest suites
```

## Develop

```bash
npm install
npm run dev        # http://localhost:5173
npm test           # 26 tests
npm run build      # tsc -b && vite build
npm run preview    # serve the production build on :4173
```

Node 18 or newer.

## The demonstration

`DemoWorkspace.tsx` runs in the browser with sample data and is labelled as a demonstration in
the page and in the panel header. It is not the extension, and it does not call the backend.
What it does share with the backend is the logic:

- the duplicate check uses the same cosine similarity over word counts and the same 0.8
  threshold as `hydra_service.py`, plus an exact URL match;
- sprint and per-member progress use the same checklist rule as `progress_service.py`;
- merging a duplicate keeps one record, increments the mention count and adds the contributor,
  mirroring the merge choices the backend offers.

Visitors can share a note or a URL, hit the duplicate branch deliberately with the "Try a
duplicate" button, merge it, filter the feed by member, search it, and tick checklist items to
watch the sprint percentage recalculate.

## Screenshots

Every image in `public/shots` is a screenshot of the built extension, not a mockup. They were
captured with Playwright driving Chromium 131 with the extension loaded unpacked
(`apps/extension/build/chrome-mv3-prod`), at a 430x880 viewport, against the FastAPI service
running locally and seeded through its own REST API. The capture script lives outside this repo
because it depends on a browser install; `DEPLOY.md` records the steps to reproduce it.

One detail is visible rather than hidden: at 430px the panel's eight tabs need horizontal
scrolling, and the screenshots show that.

## Deploy

Vercel, static build, root directory `landing`. See `DEPLOY.md`.

## Known limits

- No Chrome Web Store listing exists, so no one-click install.
- The demonstration uses sample data; it does not call the API.
- The site does not claim the extension stores data anywhere it does not.
- The backend's store is in memory, so a restart clears the workspace. The site says so.
