"""The URL the session builds from TEAMOS_DATABASE_URL.

A bare `postgresql://` copied from a hosting dashboard used to reach SQLAlchemy as
psycopg2, which this project does not install, so the deployed service failed at
startup the first time a real database was wired.
"""
from app.db import session


def test_bare_postgresql_url_gets_the_psycopg_driver(monkeypatch):
    monkeypatch.setenv("TEAMOS_DATABASE_URL", "postgresql://u:p@h:5432/db")
    assert session.database_url() == "postgresql+psycopg://u:p@h:5432/db"


def test_postgres_scheme_is_normalised(monkeypatch):
    monkeypatch.setenv("TEAMOS_DATABASE_URL", "postgres://u:p@h:5432/db")
    assert session.database_url() == "postgresql+psycopg://u:p@h:5432/db"


def test_an_explicit_driver_is_left_alone(monkeypatch):
    monkeypatch.setenv("TEAMOS_DATABASE_URL", "postgresql+psycopg://u:p@h:5432/db")
    assert session.database_url() == "postgresql+psycopg://u:p@h:5432/db"


def test_empty_url_stays_empty(monkeypatch):
    monkeypatch.setenv("TEAMOS_DATABASE_URL", "")
    assert session.database_url() == ""
