"""Database session for write-through persistence.

Persistence is on when `TEAMOS_DATABASE_URL` names a Postgres database. Without it
the API keeps its in-memory store only, which is what the test suite runs against.

Nothing here connects at import time, so a deployment without a database still
starts and still serves.
"""
import os
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def database_url() -> str:
    """The URL, with the driver named.

    A URL copied from a hosting dashboard is a bare `postgresql://`, and SQLAlchemy
    reads that as psycopg2, which this project does not install: the deployed service
    died on `No module named 'psycopg2'` the first time a real database was wired.
    The dependency is `psycopg` (v3), so an unqualified Postgres URL gets that driver.
    """
    return _with_driver(os.getenv("TEAMOS_DATABASE_URL", "").strip())


def _with_driver(url: str) -> str:
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def _is_postgres(url: str) -> bool:
    return url.startswith("postgresql")


_engine = None
_session_factory: Optional[sessionmaker] = None


def enabled() -> bool:
    return _is_postgres(database_url())


def engine():
    global _engine, _session_factory
    url = database_url()
    if not _is_postgres(url):
        raise RuntimeError("TEAMOS_DATABASE_URL is not a Postgres URL")
    if _engine is None:
        _engine = create_engine(url, pool_pre_ping=True, future=True)
        _session_factory = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


@contextmanager
def session_scope() -> Iterator[Session]:
    engine()
    assert _session_factory is not None
    session = _session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_for_tests() -> None:
    """Drop the cached engine so a test can point at a different database."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
