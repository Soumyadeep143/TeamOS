# TeamOS backend

FastAPI service for the TeamOS workspace. The extension in `apps/extension` and the landing page in
`landing` talk to it.

    pip install .
    uvicorn app.main:app --host 127.0.0.1 --port 8000

Configuration is read from the environment; `.env.example` at the repository root lists every
variable with what it does. Two rules the service enforces on itself at startup, because both are
failures that look like success from the outside:

- `TEAMOS_ENV=production` requires an explicit auth mode and real secrets. It refuses to start with
  the development defaults rather than serving tokens anyone could forge.
- `TEAMOS_STORAGE_KEY` is required in production, so attachment bytes are never encrypted with a key
  derived from a secret that is public in this repository.

The health endpoint a hosting platform probes is `/health`. `scripts/probe_deployed_api.sh` in the
repository root checks a deployed instance properly: online, auth mode, the routes that only exist in
the newest code, anonymous calls refused, and CORS naming the landing origin rather than a wildcard.
