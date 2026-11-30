"""Read models: every aggregate is one SQL statement filtered by org or project.

Keeping the counting in SQL means the dashboard, the project page and the workbench
header can never disagree about progress, and an empty project (zero strings) is
guarded against a divide-by-zero instead of rendering ``nan``.
"""

from __future__ import annotations

import sqlite3


def percent(part: int | None, whole: int | None) -> int:
    if not whole:
        return 0
    return int(round((part or 0) * 100 / whole))


def org_kpis(db: sqlite3.Connection, org_id: int) -> dict:
    row = db.execute(
        """
        SELECT
          (SELECT COUNT(*) FROM projects p WHERE p.org_id = :org) AS projects,
          (SELECT COUNT(*) FROM source_strings s JOIN projects p ON p.id = s.project_id
             WHERE p.org_id = :org) AS strings,
          (SELECT COUNT(*) FROM locales l JOIN projects p ON p.id = l.project_id
             WHERE p.org_id = :org) AS locales,
          (SELECT COUNT(*) FROM locales l JOIN projects p ON p.id = l.project_id
             WHERE p.org_id = :org AND l.is_source = 0) AS target_locales,
          (SELECT COUNT(*) FROM translations t
             JOIN source_strings s ON s.id = t.string_id
             JOIN projects p ON p.id = s.project_id
             WHERE p.org_id = :org AND t.text <> '' AND t.state IN ('translated', 'fuzzy', 'approved')) AS written,
          (SELECT COUNT(*) FROM translations t
             JOIN source_strings s ON s.id = t.string_id
             JOIN projects p ON p.id = s.project_id
             WHERE p.org_id = :org AND t.text <> '' AND t.state = 'approved') AS approved,
          (SELECT COUNT(*) FROM translations t
             JOIN source_strings s ON s.id = t.string_id
             JOIN projects p ON p.id = s.project_id
             WHERE p.org_id = :org AND t.text <> '' AND t.state = 'fuzzy') AS fuzzy
        """,
        {"org": org_id},
    ).fetchone()
    cells = (row["strings"] or 0) * (row["target_locales"] or 0)
    return {
        "projects": row["projects"] or 0,
        "strings": row["strings"] or 0,
        "locales": row["locales"] or 0,
        "target_locales": row["target_locales"] or 0,
        "cells": cells,
        "written": row["written"] or 0,
        "approved": row["approved"] or 0,
        "fuzzy": row["fuzzy"] or 0,
        "coverage": percent(row["written"], cells),
        "approved_share": percent(row["approved"], cells),
    }


def locale_progress(db: sqlite3.Connection, project_id: int, locale_code: str) -> dict:
    row = db.execute(
        """
        SELECT l.code, l.name, l.is_source,
               COUNT(s.id) AS total,
               COALESCE(SUM(CASE WHEN t.text <> '' AND t.state IN ('translated','fuzzy','approved')
                    THEN 1 ELSE 0 END), 0) AS written,
               COALESCE(SUM(CASE WHEN t.text <> '' AND t.state = 'approved' THEN 1 ELSE 0 END), 0) AS approved,
               COALESCE(SUM(CASE WHEN t.text <> '' AND t.state = 'fuzzy' THEN 1 ELSE 0 END), 0) AS fuzzy,
               COALESCE(SUM(CASE WHEN t.text <> '' AND t.state = 'translated' THEN 1 ELSE 0 END), 0) AS translated
        FROM locales l
        LEFT JOIN source_strings s ON s.project_id = l.project_id
        LEFT JOIN translations t ON t.string_id = s.id AND t.locale_id = l.id
        WHERE l.project_id = ? AND l.code = ?
        GROUP BY l.id
        """,
        (project_id, locale_code),
    ).fetchone()
    if row is None:
        return {
            "code": locale_code,
            "name": locale_code,
            "is_source": 0,
            "total": 0,
            "written": 0,
            "approved": 0,
            "fuzzy": 0,
            "translated": 0,
            "open": 0,
            "percent": 0,
        }
    total = row["total"] or 0
    written = row["written"] or 0
    return {
        "code": row["code"],
        "name": row["name"],
        "is_source": row["is_source"],
        "total": total,
        "written": written,
        "approved": row["approved"] or 0,
        "fuzzy": row["fuzzy"] or 0,
        "translated": row["translated"] or 0,
        "open": max(total - written, 0),
        "percent": percent(written, total),
    }


def project_locale_progress(db: sqlite3.Connection, project_id: int) -> list[dict]:
    codes = [
        row["code"]
        for row in db.execute(
            "SELECT code FROM locales WHERE project_id = ? ORDER BY is_source DESC, code", (project_id,)
        ).fetchall()
    ]
    return [locale_progress(db, project_id, code) for code in codes]


def project_summary(db: sqlite3.Connection, project: sqlite3.Row) -> dict:
    locales = project_locale_progress(db, project["id"])
    targets = [item for item in locales if not item["is_source"]]
    total_cells = sum(item["total"] for item in targets)
    written_cells = sum(item["written"] for item in targets)
    strings = db.execute(
        "SELECT COUNT(*) AS n FROM source_strings WHERE project_id = ?", (project["id"],)
    ).fetchone()["n"]
    return {
        "project": project,
        "locales": locales,
        "targets": targets,
        "languages": len(targets),
        "strings": strings or 0,
        "cells": total_cells,
        "written": written_cells,
        "percent": percent(written_cells, total_cells),
        "approved": sum(item["approved"] for item in targets),
        "fuzzy": sum(item["fuzzy"] for item in targets),
    }


def org_projects(db: sqlite3.Connection, org_id: int, search: str | None = None) -> list[dict]:
    if search:
        rows = db.execute(
            "SELECT * FROM projects WHERE org_id = ? AND (lower(name) LIKE ? OR lower(slug) LIKE ?) "
            "ORDER BY name",
            (org_id, f"%{search.lower()}%", f"%{search.lower()}%"),
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM projects WHERE org_id = ? ORDER BY created_at DESC, name", (org_id,)
        ).fetchall()
    return [project_summary(db, row) for row in rows]


def recent_activity(db: sqlite3.Connection, org_id: int, limit: int = 8) -> list[sqlite3.Row]:
    return db.execute(
        """
        SELECT a.action, a.detail, a.created_at, u.display_name, u.username, p.name AS project_name, p.slug AS project_slug
        FROM activity a
        LEFT JOIN users u ON u.id = a.user_id
        LEFT JOIN projects p ON p.id = a.project_id
        WHERE a.org_id = ?
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT ?
        """,
        (org_id, limit),
    ).fetchall()


def string_state_matrix(db: sqlite3.Connection, project_id: int) -> dict[int, dict[str, str]]:
    """Map string id -> {locale code: state} for the project's target locales."""
    matrix: dict[int, dict[str, str]] = {}
    rows = db.execute(
        """
        SELECT t.string_id, l.code, t.state, t.text
        FROM translations t
        JOIN locales l ON l.id = t.locale_id
        JOIN source_strings s ON s.id = t.string_id
        WHERE s.project_id = ? AND l.is_source = 0
        """,
        (project_id,),
    ).fetchall()
    for row in rows:
        state = row["state"] if (row["text"] or "").strip() else "untranslated"
        matrix.setdefault(row["string_id"], {})[row["code"]] = state
    return matrix


def project_strings(db: sqlite3.Connection, project_id: int, search: str | None = None) -> list[sqlite3.Row]:
    if search:
        return db.execute(
            "SELECT * FROM source_strings WHERE project_id = ? AND (lower(msgid) LIKE ? OR lower(source_text) LIKE ?) "
            "ORDER BY msgid",
            (project_id, f"%{search.lower()}%", f"%{search.lower()}%"),
        ).fetchall()
    return db.execute(
        "SELECT * FROM source_strings WHERE project_id = ? ORDER BY msgid", (project_id,)
    ).fetchall()


def workbench_rows(
    db: sqlite3.Connection, project_id: int, locale_code: str, state_filter: str | None = None
) -> list[dict]:
    """Every source string with its translation in one locale (left-joined)."""
    rows = db.execute(
        """
        SELECT s.id, s.msgid, s.source_text, s.context, s.developer_comment,
               t.id AS translation_id, COALESCE(t.text, '') AS text,
               COALESCE(t.state, 'untranslated') AS state, t.updated_at
        FROM source_strings s
        LEFT JOIN locales l ON l.project_id = s.project_id AND l.code = ?
        LEFT JOIN translations t ON t.string_id = s.id AND t.locale_id = l.id
        WHERE s.project_id = ?
        ORDER BY s.msgid
        """,
        (locale_code, project_id),
    ).fetchall()
    result = []
    for row in rows:
        state = row["state"] if (row["text"] or "").strip() else "untranslated"
        if state_filter and state_filter != "all" and state != state_filter:
            continue
        result.append(
            {
                "id": row["id"],
                "msgid": row["msgid"],
                "source_text": row["source_text"],
                "context": row["context"],
                "developer_comment": row["developer_comment"],
                "text": row["text"],
                "state": state,
                "updated_at": row["updated_at"],
            }
        )
    return result


def state_counts(rows: list[dict]) -> dict[str, int]:
    counts = {"all": len(rows), "untranslated": 0, "translated": 0, "fuzzy": 0, "approved": 0}
    for row in rows:
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    return counts
