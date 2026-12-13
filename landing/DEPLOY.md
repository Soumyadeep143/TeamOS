# Deploy notes

## Vercel

The site is a static Vite build. On Vercel:

1. New project, import `Soumyadeep143/TeamOS`.
2. Root directory: `landing`.
3. Framework preset: Vite. Build command `npm run build`, output directory `dist`.
4. Node 18 or newer. No environment variables are required.

A push to `main` that touches `landing/` rebuilds the site. The same project can be created
through the API:

```bash
curl -s -X POST "https://api.vercel.com/v11/projects?teamId=$TEAM" \
  -H "Authorization: Bearer $VERCEL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"teamos-landing","framework":"vite","rootDirectory":"landing",
       "gitRepository":{"type":"github","repo":"Soumyadeep143/TeamOS"}}'
```

## Reproducing the screenshots

The screenshots in `public/shots` come from the extension itself:

```bash
# 1. build the extension
cd apps/extension && pnpm install && pnpm exec plasmo build

# 2. run the backend
cd ../backend && pip install fastapi uvicorn
uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. seed it through its own API (POST /context/share, POST /task/, PATCH /member/{id})

# 4. drive Chromium with the extension loaded
#    chrome --load-extension=apps/extension/build/chrome-mv3-prod
#    then screenshot chrome-extension://<id>/popup.html and /sidepanel.html at 430x880
```

`--load-extension` no longer works in branded Chrome 137 and later, so the captures were taken
with a Playwright Chromium build, which still loads unpacked extensions.

## Local checks before a deploy

```bash
npm test          # 26 tests: similarity, progress, feed operations, screenshot assets
npm run build     # type check plus production build
npm run preview   # serve dist on :4173 and check 360, 390, 768, 1366, 1920, 2560 widths
```
