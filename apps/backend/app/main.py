import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.ai import router as ai_router
from app.api.activity import router as activity_router
from app.api.api_keys import router as api_keys_router
from app.api.audit import router as audit_router
from app.api.comments import router as comments_router
from app.api.auth import router as auth_router
from app.api.context import router as context_router
from app.api.members import router as members_router
from app.api.notifications import router as notifications_router
from app.api.progress import router as progress_router
from app.api.storage import router as storage_router
from app.api.saved import router as saved_router
from app.api.tasks import router as tasks_router
from app.api.timeline import router as timeline_router
from app.api.webhooks import router as webhooks_router
from app.api.websocket import router as websocket_router, ws_router
from app.api.workspace import router as workspace_router
from app.core.config_guard import enforce_startup_configuration
from app.core.security import auth_mode
from app.core.store import db
from app.services.storage_service import storage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger("teamos.main")

# Fail closed before anything is served. See app/core/config_guard.py.
enforce_startup_configuration()

app = FastAPI(
    title="TeamOS Backend",
    description="FastAPI backend for the TeamOS collaborative browser workspace.",
    version="0.2.0",
)

# Bearer tokens travel in the Authorization header, never in cookies, so a
# browser cannot attach credentials to a cross-site request on the user's behalf.
# Credentials stay off for that reason, which is also what makes a wildcard
# origin safe here: a Chrome extension's origin (chrome-extension://<id>) is not
# knowable ahead of time.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("TEAMOS_CORS_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Workspace-Id"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


for router in (
    activity_router,
    audit_router,
    comments_router,
    saved_router,
    api_keys_router,
    webhooks_router,
    auth_router,
    workspace_router,
    members_router,
    context_router,
    tasks_router,
    progress_router,
    notifications_router,
    timeline_router,
    ai_router,
    storage_router,
    websocket_router,
    ws_router,
):
    app.include_router(router)


@app.on_event("startup")
def on_startup():
    # Load the workspace from Postgres when one is configured. Without a database
    # this is a no-op and the in-memory demo seed is what the API serves.
    from app.db import persistence
    from app.db.session import enabled as persistence_enabled

    if persistence_enabled():
        loaded = persistence.load_into(db)
        if loaded:
            logger.info("Loaded %d workspace(s) from Postgres", loaded)
        else:
            logger.warning(
                "Postgres is configured but holds no workspaces; serving the in-memory "
                "demo seed and writing nothing to the database"
            )

    swept = storage.sweep_expired()
    if swept:
        logger.info("Retention sweep removed %d expired attachment(s)", swept)
    mode = auth_mode()
    logger.info("TeamOS backend starting. auth mode=%s", mode)
    if mode == "local":
        logger.warning(
            "Local auth mode: tokens are signed with TEAMOS_JWT_SECRET (a development "
            "default is in use if the variable is unset). Set TEAMOS_AUTH_MODE=supabase "
            "and TEAMOS_SUPABASE_URL for real accounts."
        )
    elif mode == "supabase" and not os.getenv("TEAMOS_SUPABASE_URL"):
        logger.error("auth mode is supabase but TEAMOS_SUPABASE_URL is unset; every request will 401")


@app.on_event("shutdown")
def on_shutdown():
    logger.info("TeamOS backend shutting down")


@app.get("/")
def health():
    return {"status": "online", "version": app.version, "auth_mode": auth_mode()}


@app.get("/health")
def health_check():
    """The path a hosting platform probes.

    Render and most others default to /health and treat a 404 there as an unhealthy service, which is
    a deployment that never goes live while the application is perfectly fine. Kept separate from / so
    the root can stay a human-readable answer.
    """
    return {"status": "online", "version": app.version, "auth_mode": auth_mode()}
