# Deployment report

## Live, current build

The production alias now serves the build of `e5eeae8`, which includes everything through the
cold-start work and the web font fix. The earlier stall was the account's daily deployment cap
(`api-deployments-free-per-day`); the git queue picked the build up again at 19:14 IST after an empty
commit, and the live page now carries `display=optional`.

| Deployment | Commit | State | Notes |
| --- | --- | --- | --- |
| `teamos-landing-k3ly6arbg` | `053da5b` | READY | Authenticated backend copy |
| latest | `e5eeae8` | READY | Font fix live; mobile CLS 0.125 to 0 |

Measured on the live build at 19:14 IST, Lighthouse 12.2.1: mobile 89 / 100 / 100 / 100 (LCP 3.0s,
CLS 0, TBT 0ms), desktop 99 / 100 / 100 / 100 (LCP 0.8s, CLS 0).

## Waiting to deploy

The Vercel cap is **account-wide**, not per project, and the reset field in the refusal
reads as now plus 24 hours on every attempt, so it drifts forward and is not a useful
clock. Measured on 14 December 2026 at 00:18 IST:

- `GET /v6/deployments?limit=100` for the team returned 100 deployments spanning about 100
  minutes, with langgraph 18, ai-news 17, prodintel 12, staysense 10, asteroid 8, ecovision
  7 and the rest among them. TeamOS itself has 7 deployments in the last day.
- So the counter is shared with the other nine projects, a slot frees and is consumed
  continuously, and "last successful TeamOS deployment plus a fixed interval" predicts
  nothing. The useful predictor is the newest successful deployment on the account plus
  about fourteen minutes.
- Two attempts at 00:18 and 00:19 IST both returned `payment_required`. No manual deploy
  has landed since.

Committed and not live, in the order they were made:

| Change | Commit | Verified how |
| --- | --- | --- |
| Touch targets raised across all interactive elements | `abd6291` | Local build, twelve viewports, 0 elements under 24px |
| Strict CSP, self-hosted fonts, panel tab strip fits | `323ad5c` | Production build served with the same headers; 60 of 60 header bands identical |
| Opaque sticky header plus the overlap check | `4d29660` | Control run fails on the old translucent rule |
| Reshot gallery and the WebSocket dependency | `9bd18e5` | 11 captures from the current build; socket receives a real PAGE_SHARED frame |
| Panel page background, hero framing check | `edd0ca0` | Control run fails on the previous capture |
| "Try a new note" sample is actually new | `4139702` | Fails on the old text, passes on the new |

## Security headers

`landing/vercel.json` sends a Content-Security-Policy (`default-src 'self'`, `script-src 'self'`,
`style-src 'self'`, `font-src 'self'`, `img-src 'self' data:`, `connect-src 'self'`,
`frame-ancestors 'none'`, `object-src 'none'`), `X-Frame-Options: DENY`,
`Strict-Transport-Security`, `Referrer-Policy: strict-origin-when-cross-origin`,
`X-Content-Type-Options: nosniff`, `Permissions-Policy` denying camera, microphone, geolocation and
payment, and immutable caching for hashed assets.

Fonts are self-hosted, so the page makes no request to a third-party origin. Measured on the
production build through a local server that replays these headers, Lighthouse 12.2.1:
performance 95, accessibility 100, best-practices 100, SEO 100, LCP 2.6s, FCP 2.0s, CLS 0,
TBT 20ms. Self-hosting replaced a render-blocking Google Fonts request; the same build measured 87
and LCP 3.2s before the change.

## Live

| Surface | URL | Host | Status |
| --- | --- | --- | --- |
| Landing page | https://teamos-landing.vercel.app | Vercel, project `teamos-landing` | Live, public, HTTP 200 |
| Repository | https://github.com/Soumyadeep143/TeamOS | GitHub | Public |
| Backend API | live, free plan | https://teamos-api-5aqu.onrender.com | Render web service `teamos-api` from `apps/backend`, plan free, region ohio, health probe `/health`, CORS naming the landing origin only. Verified by `scripts/probe_deployed_api.sh`, seven checks passing, not by a deploy status |
| Extension | none published | | Unpacked install only |

## Vercel configuration

- Project id `prj_kY3eeLSwkVirlJ9QVJBZuEo6LckB`, team `soumyadeep143s-projects`.
- Linked repository `Soumyadeep143/TeamOS`, root directory `landing`, framework preset Vite.
- Build `npm run build`, output `dist`. No environment variables.
- Production aliases: `teamos-landing.vercel.app` and the team-scoped alias.

## Push to deploy, verified

Deployment history on the project, all triggered by a push to `main`, no manual deploy:

| Commit | Message | Result |
| --- | --- | --- |
| `11764a1` | Add TeamOS landing page with real extension screenshots and a workspace demo | READY |
| `b9561e0` | Use a colon in the page title instead of a dash | READY |
| `523ac53` | Fix heading order and image aspect ratio, load fonts without blocking first paint | READY |
| `7d74ae7` | Serve a 64px favicon instead of the 576KB extension icon | READY |
| `6357850` | Audit TeamOS, record the API inventory and the test, responsive and deployment evidence | READY |
| `053da5b` | Authenticate TeamOS and isolate workspaces | READY |

Each push appeared in the Vercel deployment list within seconds with the commit sha as its source,
built, and moved to READY without any API call from this side.

Deployment URLs other than the production alias return 302 to the Vercel login. That is the
project's deployment protection, not a broken build: the production alias serves the page.

## Reproduce the deploy

```bash
git clone https://github.com/Soumyadeep143/TeamOS.git
cd TeamOS/landing
npm ci
npm test
npm run build
npm run preview   # http://localhost:4173
```

Create the Vercel project once:

```bash
curl -s -X POST "https://api.vercel.com/v11/projects?teamId=$TEAM" \
  -H "Authorization: Bearer $VERCEL_TOKEN" -H "Content-Type: application/json" \
  -d '{"name":"teamos-landing","framework":"vite","rootDirectory":"landing",
       "gitRepository":{"type":"github","repo":"Soumyadeep143/TeamOS"}}'
```

After that, a push to `main` is the whole deploy.

## Render free tier policy

Recorded so no later pass invents a warm-up loop:

- A free Render web service sleeps after 15 minutes without inbound traffic and takes about a minute to wake. The workspace shares 750 free instance-hours a month, so one service held warm around the clock would use 720 of them.
- Nothing is kept warm. No cron ping, no self-ping, no external uptime checker exists in this repository, and none should be added.
- Cold first requests are handled in the interface: the side panel's waiting state names the free instance, the sleep window and the likely wait, shows the attempt and elapsed time with a progressbar, and retries on a 2s to 30s backoff until the backend answers.
- TeamOS has no backend on Render at all today. The API runs on localhost for the tests, so there is no deployed service to keep warm or to wake.

## What is not deployed, and why

- **The extension.** There is no Chrome Web Store listing and no signed release. Installing means
  building it and loading `apps/extension/build/chrome-mv3-prod` unpacked. The landing page states
  this in the Install section and in the status band.
- **The backend.** Live at https://teamos-api-5aqu.onrender.com on Render's free plan, service
  `teamos-api`, region ohio, deploying `apps/backend` from `main` with `pip install .` and
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health probe `/health`. Environment:
  `TEAMOS_ENV=production`, `TEAMOS_AUTH_MODE=supabase`, the Supabase project URL,
  `TEAMOS_CORS_ORIGINS=https://teamos-landing.vercel.app`, and Render-generated `TEAMOS_JWT_SECRET`
  and `TEAMOS_STORAGE_KEY`. `render.yaml` in the repository describes the same service, so it can be
  recreated from the blueprint.

  Verified by probing the live URL rather than by reading a deploy status:

      probing https://teamos-api-5aqu.onrender.com
        ok    health answers online (status 200 application/json)
        ok    health answers JSON rather than an HTML fallback (200 application/json)
        ok    an unknown path 404s, so no catch-all is answering (404 application/json)
        ok    auth mode is supabase, the only mode production accepts
        ok    the deployed code has the webhook routes
        ok    the deployed code has the destination kind field
        ok    an anonymous call is refused (status 401)
        ok    CORS allows the landing origin (access-control-allow-origin: https://teamos-landing.vercel.app)
        ok    CORS does not answer a foreign origin (no header)
      PASS

  A status code alone would not be a health check: where a frontend build exists, a single-page
  catch-all can answer `/health` with index.html and a 200. This service does not serve the frontend,
  so the probe now checks the content type and the body as well, and checks that an unknown path still
  404s rather than being swallowed by a fallback. All three answer correctly here.

  The two route checks matter more than the health check: the webhook routes and the destination
  `kind` field exist only in commits from tonight, so a service answering them is serving the newest
  code and not an older build that happens to be up.

  Three defects were found by actually deploying, none of which a local test had caught:

  1. The health endpoint was at `/` only. Render probes `/health`, treats a 404 as unhealthy, and
     would have kept a healthy service permanently out of rotation. `/health` now exists, with a test.
  2. `pip install .` could not build at all: setuptools had no idea the application lives in `app/`.
     The build failed in twelve seconds with `Exited with status 1` and no explanation. Package
     discovery is now declared.
  3. The service then started and died with `ModuleNotFoundError: No module named 'jwt'`. `pyjwt` and
     `cryptography` are imported by the code and were never declared, because both happened to be
     installed in the development environment. Both are declared now, verified by installing only the
     declared dependencies into a fresh virtualenv and serving `/health` from it.

  Three limits, in the words the readiness row uses: there is no database, so the service runs on the
  in-memory store and loses everything on restart or sleep; the free tier sleeps after inactivity, so
  the first request after a quiet period takes about a minute; and production only accepts Supabase
  tokens, so real sign-in depends on the Supabase harness account that is still outstanding. A
  deployed API nobody can sign in to is honest progress, not a finished product.

  What is already proven about it, locally, with the exact production environment the blueprint sets
  (`TEAMOS_ENV=production`, `TEAMOS_AUTH_MODE=supabase`, the Supabase URL, the landing origin, a
  generated JWT secret and a generated storage key):

  - the service starts and `/health` answers `200 {"status":"online","version":"0.2.0","auth_mode":"supabase"}`
  - the config guard still refuses a forgeable production setup, so a misconfigured service fails to
    start instead of serving
  - `scripts/probe_deployed_api.sh <url>` passes all seven of its checks against that local instance,
    which is what makes it a probe rather than a wish: health, auth mode, the webhook routes, the
    destination `kind` field, anonymous calls refused with 401, CORS allowing the landing origin, and
    CORS not answering a foreign origin

  One defect this pre-flight caught: the health endpoint was at `/` only, so `healthCheckPath: /health`
  would have 404ed and Render would have kept the service out of rotation while it was perfectly
  healthy. `/health` now exists and a test pins it.

## Screenshots shipped with the site

Captured from the built extension running against the local backend: `01-popup`, `02-dashboard`,
`03-team`, `04-feed`, `05-tasks`, `06-ai`, `07-knowledge`, `08-search`, `09-timeline`,
`10-search-query`, `11-feed-after-share`. The backend was seeded through its own REST API before
capture, and `11-feed-after-share` is the result of a share typed into the panel during the run.

## Required configuration for a production backend, 14 December 2026

The service now refuses to start in production without these, which is deliberate
(`app/core/config_guard.py`). A deploy that omits them fails loudly at boot instead of serving
forgeable tokens:

- `TEAMOS_ENV=production`
- `TEAMOS_AUTH_MODE=supabase`
- `TEAMOS_SUPABASE_URL=https://<project>.supabase.co` (or `TEAMOS_SUPABASE_JWT_SECRET` for a legacy
  HS256 project)
- `TEAMOS_STORAGE_KEY`, a real secret, or attachments would be encrypted with a key derived from the
  public repository secret
- `TEAMOS_DATABASE_URL` for persistence, and `TEAMOS_CORS_ORIGINS` for the landing origin

With `TEAMOS_ENV` unset the service behaves exactly as before, which is what keeps a local clone and
the test suite working.

## Why a push does not deploy, established 14 December 2026, 20:38Z

Thirteen pushes to `main` produced no deployment record. The cause is not the git link and not the
webhook: GitHub records a commit status on every pushed commit from the `Vercel` context with state
`failure`, and its target URL is

    https://vercel.com/soumyadeep143s-projects?upgradeToPro=build-rate-limit

So the push reaches Vercel, Vercel declines to build because the account has hit its build rate
limit, and reports the refusal back to GitHub. A refused build creates no deployment, which is why
the deployment list looked empty rather than failed.

Two consequences worth writing down:

- **A push is gated by that limit**, not only an API or CLI deploy. The earlier assumption that a push
  bypasses it is contradicted by the status object above.
- **The deployment list is not a health check.** The honest signal is the commit status on the pushed
  SHA: `GET /repos/Soumyadeep143/TeamOS/commits/main/status`.

The status text is "Deployment rate limited - retry in 24 hours". That text is generic: slots do free
before then, and builds landed on other projects in this account within the same hours. So a real
commit is pushed normally rather than held back, because a refused push creates no build and costs
nothing; empty commits are not manufactured to fish for slots, and the same commit is not re-pushed.

Until a build lands, the live landing serves `e5eeae8` (`assets/index-jEVMdbsv.js`) and nothing
pushed tonight is visible to anyone.

Operational lesson, one line: **the deployment list is not a health check; the commit status on the
pushed SHA is.**

## Artifact credential scan, 14 December 2026

TeamOS deploys the landing as static files and ships the extension as an unpacked build, so the
artifact is the thing that reaches a user. `scripts/check_deployment_artifact.py` reads every text
file in an artifact and fails if anything matches a credential shape: Google API keys, OpenAI and
GitHub tokens, AWS access keys, Slack tokens, JWTs, private key blocks, a Supabase `service_role`
string, or a `VERCEL_OIDC_TOKEN`. The match is on the value, not on a variable name, because a key
inlined by a build step has no variable name left to inspect. Documented placeholders are ignored.

Result against the artifacts built on 14 December:

    landing/dist:                            3 text files scanned, 0 credential-shaped
    apps/extension/build/chrome-mv3-prod:    6 text files scanned, 0 credential-shaped
    PASS: 9 files scanned, no credential-shaped value in any artifact

Patterns cover Google, OpenAI, Anthropic, GitHub, AWS, Slack, JWTs, private-key blocks, a Supabase
`service_role` string, a Postgres URI carrying a password, a `VERCEL_OIDC_TOKEN`, and an env-shaped
`NAME=value` line.

### Testing the scanner itself

Two ways a scanner like this fails silently, and both have been seen in real projects:

- the placeholder filter is wide enough to swallow a true positive, because the planted value sat
  near a word like "fake" on the same line
- a pattern is too narrow to match a real key, so a whole class of key is never reported (an OpenAI
  pattern that forbids hyphens misses every `sk-proj-` key)

So the placeholder window is 20 characters either side of the match, and nothing more: only a
placeholder marker sitting immediately next to a value excuses it. And `scripts/test_artifact_scan.py`
plants one randomly generated, realistically shaped key per pattern into a scratch artifact, wrapped
in ordinary minified code, and requires the scanner to report each one by name.

14 of 14 patterns reported, placeholders stayed quiet:

    google api key, openai key (both sk- and sk-proj- shapes), anthropic key, github token
    (ghp_ and gho_), aws access key, slack token, jwt, supabase service key, postgres uri with a
    password, vercel oidc token, private key block, env-shaped assignment

And the test can fail: with the OpenAI pattern deleted from a copy of the scanner, it reports both
OpenAI cases as MISS and exits 1. A harness that has never failed is not a harness either.

The check has a control, because a scan that has never failed is not evidence: planting a Google-key
shaped value in a scratch artifact makes it exit non-zero and name the file and line, and a second
planted copy carrying an Anthropic key, a Postgres URI with a password and an env-shaped assignment
reports 3 matches by pattern and exits 1.

### Build-time-public variables

The check above reads the artifact. The complementary check reads the source, because a public
prefix is a promise to the bundler: `VITE_`, `REACT_APP_`, `NEXT_PUBLIC_` and, in this project,
`PLASMO_PUBLIC_` all mean "inline this into client code". The name is the whole risk surface, so
`check_deployment_artifact.py --public-vars .` lists every public-prefixed name the source uses and
says what the env files give it.

Result on 14 December: 5 public variables named, 0 with a credential-shaped value.

    PLASMO_PUBLIC_SUPABASE_URL               empty in every env file
    PLASMO_PUBLIC_SUPABASE_PUBLISHABLE_KEY   empty in every env file
    PLASMO_PUBLIC_SUPABASE_ANON_KEY          no value in any env file
    PLASMO_PUBLIC_API_BASE_URL               no value in any env file
    PLASMO_PUBLIC_WS_BASE_URL                no value in any env file

The landing names no public variable at all, so nothing about it is inlined at build time; the only
environment-shaped string in its bundle is the `http://localhost:8000` default quoted inside a
documentation paragraph.

The production environment is empty as well: the Vercel project has 0 environment variables and a
hidden-production count of 0, so there is no build-time value to inline and nothing to leak. The
extension artifact on disk was built without the `PLASMO_PUBLIC_` values, so its Supabase URL and
key compile to empty strings; a build that signs in needs them set, which `.env.example` documents.

Two honest notes:

- `.vercelignore` is kept but is **not** evidence of anything measurable here. The CLI applies it at
  upload time, not at build time, so it cannot be shown to shrink a bundle locally. This project is
  static-only on Vercel anyway: no `api/` directory, no `functions` key, and the build output is
  `index.html` plus hashed assets, fonts and screenshots, so there is no `filePathMap` at all.
- The only env file tracked in the repository is `.env.example`, and every credential line in it is
  a placeholder (`your_gemini_api_key_here` and similar). No `.env.local` or `.vercel` directory
  exists at the root, so no `VERCEL_OIDC_TOKEN` was left behind by a link.

## How the live claim is verified

A local build compared to a served file is not evidence. The same source built twice can produce
different bytes, because dependency resolution drifts and because anything inlined at build time
differs between a laptop and the deployment. A match is worth noting as corroboration; a mismatch
proves nothing either. So the live claim rests on a content marker, which is reproducible by anyone
without a build:

    # the sentence the newest landing commit removed
    curl -s https://teamos-landing.vercel.app/assets/index-DdoM2E7F.js | grep -c \
      "Anthropic context engineering notes: compaction, sub-agent boundaries"
    # 0

    # the sentence that commit added
    curl -s https://teamos-landing.vercel.app/assets/index-DdoM2E7F.js | grep -c \
      "Design review moves to 4pm Thursday"
    # 1

That marker comes from commit 4139702, the newest commit touching landing source. The live bundle
contains the post-fix text and none of the text it replaced, so the code served at the production
domain is at or after that commit.

Two stronger checks were attempted and are not available on this project:

- **Served against served.** The immutable deployment URL for the production deployment
  (`teamos-landing-cio761fs2-...vercel.app`) is behind Vercel SSO: an unauthenticated request gets a
  302 to `vercel.com/sso-api`, so its bytes cannot be compared to the alias's without a signed-in
  browser.
- **The deployment's stored files.** `GET /v6/deployments/{id}/files` answers `File tree not found`
  for this deployment, so the artifact cannot be pulled back through the API either.

The marker's own limit: it cannot see a string the code builds at run time, since the pieces are not
adjacent in the bundle. That is why the marker is a literal sentence rather than an assembled one.
