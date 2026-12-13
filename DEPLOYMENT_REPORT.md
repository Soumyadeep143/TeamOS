# Deployment report

## Live, current build

The production alias serves the build of `053da5b` (authenticated backend, updated status and limits
copy on the page).

Two commits sit on `main` without a deployment of their own:

| Commit | Content | Why it is not deployed |
| --- | --- | --- |
| `5aa027c` | Deployment report only | Outside `landing/`, so Vercel skips the build |
| `719168a` | `display=optional` on the web font, to remove the mobile font-swap shift | The Vercel account hit its daily deployment cap: `api-deployments-free-per-day`, 100 of 100 used. A manual `POST /v13/deployments` was refused with `payment_required`, and no git-triggered build appeared for that commit |

Nothing else differs between `053da5b` and `main`. The font change is committed and goes live on the
next successful build.

## Live

| Surface | URL | Host | Status |
| --- | --- | --- | --- |
| Landing page | https://teamos-landing.vercel.app | Vercel, project `teamos-landing` | Live, public, HTTP 200 |
| Repository | https://github.com/Soumyadeep143/TeamOS | GitHub | Public |
| Backend API | none deployed | | The extension targets `localhost:8000` |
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
- **The backend.** It runs on `localhost:8000` for the screenshots and for the browser tests. It
  has no auth and an in-memory store, so putting it on a public host would publish an open API with
  no persistence. That is a decision for the owner, not a deploy step to take quietly.

## Screenshots shipped with the site

Captured from the built extension running against the local backend: `01-popup`, `02-dashboard`,
`03-team`, `04-feed`, `05-tasks`, `06-ai`, `07-knowledge`, `08-search`, `09-timeline`,
`10-search-query`, `11-feed-after-share`. The backend was seeded through its own REST API before
capture, and `11-feed-after-share` is the result of a share typed into the panel during the run.
