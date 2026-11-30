"""Catalogue exports: gettext ``.po`` and a JSON catalogue.

Both routes resolve the project through ``WHERE id = ? AND org_id = ?`` so another
workspace's catalogue is a 404. The .po writer escapes the four characters gettext
requires and sorts entries by message id so consecutive exports diff cleanly.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from flask import Blueprint, Response, abort, g

from db import get_db

from . import queries
from .auth import login_required
from .translation_service import utc_stamp

bp = Blueprint("exports", __name__, url_prefix="/projects")


def _scoped_project(db: sqlite3.Connection, project_id: int) -> sqlite3.Row:
    row = db.execute(
        "SELECT * FROM projects WHERE id = ? AND org_id = ?", (project_id, g.user["org_id"])
    ).fetchone()
    if row is None:
        abort(404)
    return row


def _scoped_locale(db: sqlite3.Connection, project_id: int, code: str) -> sqlite3.Row:
    row = db.execute(
        "SELECT * FROM locales WHERE project_id = ? AND code = ?", (project_id, code)
    ).fetchone()
    if row is None or row["is_source"]:
        abort(404)
    return row


def catalogue_entries(db: sqlite3.Connection, project_id: int, locale_id: int) -> list[dict]:
    rows = db.execute(
        """
        SELECT s.msgid, s.source_text, s.context, s.developer_comment,
               COALESCE(t.text, '') AS text, COALESCE(t.state, 'untranslated') AS state
        FROM source_strings s
        LEFT JOIN translations t ON t.string_id = s.id AND t.locale_id = ?
        WHERE s.project_id = ?
        ORDER BY s.msgid
        """,
        (locale_id, project_id),
    ).fetchall()
    entries = []
    for row in rows:
        state = row["state"] if (row["text"] or "").strip() else "untranslated"
        entries.append(
            {
                "msgid": row["msgid"],
                "source_text": row["source_text"],
                "context": row["context"],
                "developer_comment": row["developer_comment"],
                "text": row["text"],
                "state": state,
            }
        )
    return entries


def escape_po(value: str) -> str:
    """Escape a value for a double-quoted .po string."""
    return (
        (value or "")
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )


def build_po(project: sqlite3.Row, locale: sqlite3.Row, entries: list[dict], exported_at: str) -> str:
    lines = [
        "# Lingoforge translation catalogue",
        f"# Project: {project['name']} ({project['slug']})",
        f"# Locale: {locale['code']} — {locale['name']}",
        "#",
        'msgid ""',
        'msgstr ""',
        f'"Project-Id-Version: {escape_po(project["slug"])} {project["id"]}\\n"',
        '"Report-Msgid-Bugs-To: \\n"',
        f'"POT-Creation-Date: {exported_at}\\n"',
        f'"PO-Revision-Date: {exported_at}\\n"',
        '"Last-Translator: Lingoforge export\\n"',
        f'"Language-Team: {escape_po(locale["name"])}\\n"',
        f'"Language: {escape_po(locale["code"])}\\n"',
        '"MIME-Version: 1.0\\n"',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Content-Transfer-Encoding: 8bit\\n"',
        '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"',
        "",
    ]
    for entry in entries:
        if entry["developer_comment"]:
            for comment_line in entry["developer_comment"].splitlines():
                lines.append(f"#. {comment_line}".rstrip())
        if entry["state"] == "fuzzy":
            lines.append("#, fuzzy")
        if entry["context"]:
            lines.append(f'msgctxt "{escape_po(entry["context"])}"')
        lines.append(f'msgid "{escape_po(entry["msgid"])}"')
        lines.append(f'msgstr "{escape_po(entry["text"])}"')
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _log_export(db: sqlite3.Connection, project: sqlite3.Row, locale: sqlite3.Row, fmt: str) -> None:
    with db:
        db.execute(
            "INSERT INTO activity (org_id, project_id, user_id, action, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                g.user["org_id"],
                project["id"],
                g.user["id"],
                "exported",
                f"{project['slug']}-{locale['code']}.{fmt}",
                utc_stamp(),
            ),
        )


@bp.get("/<int:project_id>/export/<code>")
@login_required
def export_po(project_id: int, code: str):
    db = get_db()
    project = _scoped_project(db, project_id)
    locale = _scoped_locale(db, project_id, code)
    exported_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    body = build_po(project, locale, catalogue_entries(db, project_id, locale["id"]), exported_at)
    _log_export(db, project, locale, "po")
    filename = f"{project['slug']}-{locale['code']}.po"
    return Response(
        body,
        mimetype="text/plain",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@bp.get("/<int:project_id>/export/<code>/json")
@login_required
def export_json(project_id: int, code: str):
    db = get_db()
    project = _scoped_project(db, project_id)
    locale = _scoped_locale(db, project_id, code)
    entries = catalogue_entries(db, project_id, locale["id"])
    progress = queries.locale_progress(db, project_id, code)
    catalogue = {
        "format": "lingoforge.catalogue/1",
        "project": {"id": project["id"], "slug": project["slug"], "name": project["name"]},
        "locale": {"code": locale["code"], "name": locale["name"]},
        "source_locale": project["source_locale"],
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": {
            "total": progress["total"],
            "translated": progress["written"],
            "approved": progress["approved"],
            "fuzzy": progress["fuzzy"],
            "percent": progress["percent"],
        },
        "messages": {
            entry["msgid"]: {
                "text": entry["text"],
                "state": entry["state"],
                "source": entry["source_text"],
                "context": entry["context"],
            }
            for entry in entries
        },
    }
    body = json.dumps(catalogue, ensure_ascii=False, indent=2, sort_keys=True)
    _log_export(db, project, locale, "json")
    filename = f"{project['slug']}-{locale['code']}.json"
    return Response(
        body,
        mimetype="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
