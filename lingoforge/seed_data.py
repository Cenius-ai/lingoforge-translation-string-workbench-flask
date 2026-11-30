"""Idempotent demo seed.

Every insert is check-then-insert (``ON CONFLICT DO NOTHING``) and parents are written
before children using the ids the database actually generated, so re-running
``python3 -m seed`` never duplicates a row or trips a foreign key. The boot path calls
:func:`seed_if_empty` so a fresh clone is populated before the first request.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

import db as db_module
from . import demo_content
from .validation import LOCALE_NAMES


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def seed_if_empty(db_path: str) -> int:
    """Populate the demo workspace only when no account exists yet."""
    conn = db_module.connect(db_path)
    try:
        row = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()
    finally:
        conn.close()
    if row["n"]:
        return 0
    return seed_database(db_path)


def seed_database(db_path: str, *, now: datetime | None = None) -> int:
    """Insert (or top up) the demo workspace; returns the number of accounts."""
    db_module.ensure_schema(db_path)
    moment = now or datetime.now(timezone.utc)
    conn = db_module.connect(db_path)
    try:
        with conn:
            org_ids = {spec["slug"]: _org(conn, spec) for spec in demo_content.ORGS}
            user_ids = {
                spec["username"]: _user(conn, org_ids[spec["org"]], spec) for spec in demo_content.USERS
            }
            for spec in demo_content.PROJECTS:
                _project(conn, org_ids[spec["org"]], user_ids, spec, moment)
            if conn.execute("SELECT COUNT(*) AS n FROM activity").fetchone()["n"] == 0:
                _activity(conn, org_ids, user_ids, moment)
        return conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    finally:
        conn.close()


def _org(conn: sqlite3.Connection, spec: dict) -> int:
    conn.execute(
        "INSERT INTO orgs (name, slug) VALUES (?, ?) ON CONFLICT (slug) DO UPDATE SET name = excluded.name",
        (spec["name"], spec["slug"]),
    )
    row = conn.execute("SELECT id FROM orgs WHERE slug = ?", (spec["slug"],)).fetchone()
    if row is None:
        raise RuntimeError(f"seed: org {spec['slug']} not present after insert")
    return row["id"]


def _user(conn: sqlite3.Connection, org_id: int, spec: dict) -> int:
    # Same hasher the login view verifies with — never a plaintext or second scheme.
    password_hash = generate_password_hash(spec["password"])
    conn.execute(
        "INSERT INTO users (org_id, email, username, display_name, password_hash, role) "
        "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (email) DO NOTHING",
        (org_id, spec["email"], spec["username"], spec["display_name"], password_hash, spec["role"]),
    )
    row = conn.execute("SELECT id FROM users WHERE email = ?", (spec["email"],)).fetchone()
    if row is None:
        raise RuntimeError(f"seed: user {spec['email']} not present after insert")
    return row["id"]


def _project(
    conn: sqlite3.Connection,
    org_id: int,
    user_ids: dict[str, int],
    spec: dict,
    now: datetime,
) -> None:
    owner_id = user_ids[spec["owner"]]
    created_at = _stamp(now - timedelta(days=spec["age_days"]))
    conn.execute(
        """
        INSERT INTO projects (org_id, name, slug, description, source_locale, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (org_id, slug) DO NOTHING
        """,
        (
            org_id,
            spec["name"],
            spec["slug"],
            spec["description"],
            spec["source_locale"],
            owner_id,
            created_at,
        ),
    )
    project = conn.execute(
        "SELECT id FROM projects WHERE org_id = ? AND slug = ?", (org_id, spec["slug"])
    ).fetchone()
    if project is None:
        raise RuntimeError(f"seed: project {spec['slug']} not present after insert")
    project_id = project["id"]

    locale_specs = [(spec["source_locale"], 1)] + [(code, 0) for code in spec["targets"]]
    for code, is_source in locale_specs:
        conn.execute(
            "INSERT INTO locales (project_id, code, name, is_source) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (project_id, code) DO NOTHING",
            (project_id, code, LOCALE_NAMES.get(code, code), is_source),
        )
    locale_ids = {
        row["code"]: row["id"]
        for row in conn.execute("SELECT id, code FROM locales WHERE project_id = ?", (project_id,))
    }
    if not locale_ids:
        raise RuntimeError(f"seed: project {spec['slug']} has no locales")

    for index, item in enumerate(spec["strings"]):
        added = now - timedelta(days=max(spec["age_days"] - index * 3, 0))
        conn.execute(
            """
            INSERT INTO source_strings (project_id, msgid, source_text, context, developer_comment, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (project_id, msgid) DO NOTHING
            """,
            (
                project_id,
                item["msgid"],
                item["source_text"],
                item.get("context", ""),
                item.get("developer_comment", ""),
                _stamp(added),
            ),
        )

    string_ids = {
        row["msgid"]: row["id"]
        for row in conn.execute("SELECT id, msgid FROM source_strings WHERE project_id = ?", (project_id,))
    }
    if not string_ids:
        raise RuntimeError(f"seed: project {spec['slug']} has no strings")

    for code, mapping in spec["translations"].items():
        locale_id = locale_ids.get(code)
        if locale_id is None:
            continue
        for offset, (msgid, (text, state)) in enumerate(sorted(mapping.items())):
            string_id = string_ids.get(msgid)
            if string_id is None:
                continue
            conn.execute(
                """
                INSERT INTO translations (string_id, locale_id, text, state, updated_by, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (string_id, locale_id) DO NOTHING
                """,
                (
                    string_id,
                    locale_id,
                    text,
                    state,
                    owner_id,
                    _stamp(now - timedelta(hours=6 + offset * 7)),
                ),
            )


def _activity(
    conn: sqlite3.Connection, org_ids: dict[str, int], user_ids: dict[str, int], now: datetime
) -> None:
    for entry in demo_content.ACTIVITY:
        org_id = org_ids[entry["org"]]
        project = conn.execute(
            "SELECT id FROM projects WHERE org_id = ? AND slug = ?", (org_id, entry["project"])
        ).fetchone()
        project_id = project["id"] if project else None
        conn.execute(
            "INSERT INTO activity (org_id, project_id, user_id, action, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                org_id,
                project_id,
                user_ids.get(entry["user"]),
                entry["action"],
                entry["detail"],
                _stamp(now - timedelta(minutes=entry["minutes_ago"])),
            ),
        )
