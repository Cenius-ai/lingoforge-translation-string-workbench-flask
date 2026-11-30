"""Shared fixtures: a freshly seeded SQLite database per test plus login helpers.

Hashing four demo passwords with scrypt is slow, so the demo workspace is seeded once
per session and each test gets its own copy of that database file.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lingoforge import create_app  # noqa: E402
from lingoforge.seed_data import seed_database  # noqa: E402

CSRF_RE = re.compile(r'name="csrf_token" value="([^"]+)"')

DEMO_EMAIL = "cenius@cenius.ai"
DEMO_PASSWORD = "cenius"


def csrf_from(response) -> str:
    match = CSRF_RE.search(response.get_data(as_text=True))
    assert match, "expected a CSRF token in the response body"
    return match.group(1)


def session_csrf(client) -> str:
    return csrf_from(client.get("/"))


def login(client, identity: str = DEMO_EMAIL, password: str = DEMO_PASSWORD, **kwargs):
    token = csrf_from(client.get("/login"))
    payload = {"csrf_token": token, "email": identity, "password": password}
    if kwargs.get("next_url"):
        payload["next"] = kwargs["next_url"]
    return client.post("/login", data=payload, follow_redirects=kwargs.get("follow_redirects", False))


def project_id(app, slug: str) -> int:
    with app.app_context():
        from db import get_db

        row = get_db().execute("SELECT id FROM projects WHERE slug = ?", (slug,)).fetchone()
        assert row is not None, f"seed is missing project {slug}"
        return row["id"]


def string_id(app, slug: str, msgid: str) -> int:
    with app.app_context():
        from db import get_db

        row = get_db().execute(
            "SELECT s.id FROM source_strings s JOIN projects p ON p.id = s.project_id "
            "WHERE p.slug = ? AND s.msgid = ?",
            (slug, msgid),
        ).fetchone()
        assert row is not None, f"seed is missing string {msgid}"
        return row["id"]


def copy_database(source: str, destination: str) -> None:
    src = sqlite3.connect(source)
    dest = sqlite3.connect(destination)
    try:
        src.backup(dest)
    finally:
        dest.close()
        src.close()


@pytest.fixture(scope="session")
def seeded_template(tmp_path_factory) -> str:
    path = str(tmp_path_factory.mktemp("seed") / "template.db")
    seed_database(path)
    return path


@pytest.fixture()
def make_app(tmp_path, seeded_template):
    counter = {"n": 0}

    def _make(**overrides):
        counter["n"] += 1
        db_path = str(tmp_path / f"lingoforge-{counter['n']}.db")
        copy_database(seeded_template, db_path)
        config = {
            "DB_PATH": db_path,
            "SEED_ON_BOOT": False,
            "TESTING": True,
            "SESSION_SECRET": "test-session-secret-not-a-deployment-key",
            "LOGIN_MAX_ATTEMPTS": 50,
        }
        config.update(overrides)
        application = create_app(config, bootstrap=False)
        application.config["TEST_DB_PATH"] = db_path
        return application

    return _make


@pytest.fixture()
def app(make_app):
    return make_app()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_client(client):
    login(client)
    return client


@pytest.fixture()
def translator_client(make_app):
    application = make_app(LOGIN_MAX_ATTEMPTS=50)
    client = application.test_client()
    login(client, identity="sam@lingoforge.dev", password="translator")
    client.application_ref = application
    return client
