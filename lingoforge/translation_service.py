"""The one write path for translations.

Every caller (JSON endpoint and the no-JavaScript form fallback) goes through
:func:`save_translation`, which scopes the string to the caller's org, asks the state
machine for a verdict, writes the row inside a transaction and records an activity
entry. Nothing else in the app updates ``translations.state``.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from flask import abort

from . import queries, transitions

MAX_TRANSLATION_LENGTH = 5000


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_scoped_string(db: sqlite3.Connection, org_id: int, string_id: int) -> sqlite3.Row:
    """Resolve a string through its project's org — a foreign id is a 404, not a 403."""
    row = db.execute(
        """
        SELECT s.id, s.project_id, s.msgid, s.source_text, p.org_id
        FROM source_strings s
        JOIN projects p ON p.id = s.project_id
        WHERE s.id = ? AND p.org_id = ?
        """,
        (string_id, org_id),
    ).fetchone()
    if row is None:
        abort(404)
    return row


def load_locale(db: sqlite3.Connection, project_id: int, code: str) -> sqlite3.Row:
    row = db.execute(
        "SELECT * FROM locales WHERE project_id = ? AND code = ?", (project_id, code)
    ).fetchone()
    if row is None:
        abort(404)
    return row


def save_translation(
    db: sqlite3.Connection,
    *,
    org_id: int,
    string_id: int,
    locale_code: str,
    text: str,
    requested_state: str | None,
    user: sqlite3.Row,
    project_id: int | None = None,
) -> dict:
    string_row = load_scoped_string(db, org_id, string_id)
    if project_id is not None and string_row["project_id"] != project_id:
        abort(404)
    locale = load_locale(db, string_row["project_id"], locale_code)
    if locale["is_source"]:
        abort(404)

    text = (text or "")[:MAX_TRANSLATION_LENGTH]
    existing = db.execute(
        "SELECT state, text FROM translations WHERE string_id = ? AND locale_id = ?",
        (string_id, locale["id"]),
    ).fetchone()
    current_state = existing["state"] if existing and (existing["text"] or "").strip() else "untranslated"
    target = transitions.resolve_target(current_state, text, requested_state)
    transitions.validate(current_state, target, text, user["role"])

    stamp = utc_stamp()
    with db:
        db.execute(
            """
            INSERT INTO translations (string_id, locale_id, text, state, updated_by, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (string_id, locale_id) DO UPDATE SET
                text = excluded.text,
                state = excluded.state,
                updated_by = excluded.updated_by,
                updated_at = excluded.updated_at
            """,
            (string_id, locale["id"], text, target, user["id"], stamp),
        )
        db.execute(
            "INSERT INTO activity (org_id, project_id, user_id, action, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                org_id,
                string_row["project_id"],
                user["id"],
                target,
                f"{string_row['msgid']} → {locale['code']}",
                stamp,
            ),
        )

    return {
        "string_id": string_id,
        "msgid": string_row["msgid"],
        "locale": locale["code"],
        "locale_name": locale["name"],
        "text": text,
        "state": target,
        "updated_at": stamp,
        "progress": queries.locale_progress(db, string_row["project_id"], locale["code"]),
    }
