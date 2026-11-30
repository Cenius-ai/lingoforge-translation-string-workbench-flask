"""Project, source-string and workbench screens.

Every project-scoped lookup goes through :func:`load_project`, which filters by the
signed-in user's org. A project belonging to another workspace is a 404 — identical
to a project that does not exist.
"""

from __future__ import annotations

import sqlite3

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from db import get_db

from . import queries, transitions, translation_service, validation
from .auth import login_required

bp = Blueprint("projects", __name__, url_prefix="/projects")

STATE_FILTERS = ("all", "untranslated", "translated", "fuzzy", "approved")


def load_project(db: sqlite3.Connection, project_id: int) -> sqlite3.Row:
    row = db.execute(
        "SELECT * FROM projects WHERE id = ? AND org_id = ?", (project_id, g.user["org_id"])
    ).fetchone()
    if row is None:
        abort(404)
    return row


def load_target_locale(db: sqlite3.Connection, project_id: int, code: str) -> sqlite3.Row:
    row = db.execute(
        "SELECT * FROM locales WHERE project_id = ? AND code = ?", (project_id, code)
    ).fetchone()
    if row is None or row["is_source"]:
        abort(404)
    return row


@bp.get("")
@bp.get("/")
@login_required
def index():
    db = get_db()
    search = (request.args.get("q") or "").strip()
    return render_template(
        "projects.html",
        projects=queries.org_projects(db, g.user["org_id"], search or None),
        search=search,
    )


@bp.route("/new", methods=("GET", "POST"))
@login_required
def create():
    db = get_db()
    values = {"name": "", "slug": "", "description": "", "source_locale": "en", "target_locales": []}
    errors: dict[str, str] = {}
    status = 200

    if request.method == "POST":
        data, errors = validation.validate_project_form(request.form)
        values = data
        status = 400 if errors else 200
        if not errors:
            try:
                with db:
                    cursor = db.execute(
                        "INSERT INTO projects (org_id, name, slug, description, source_locale, created_by) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            g.user["org_id"],
                            data["name"],
                            data["slug"],
                            data["description"],
                            data["source_locale"],
                            g.user["id"],
                        ),
                    )
                    project_id = cursor.lastrowid
                    db.execute(
                        "INSERT INTO locales (project_id, code, name, is_source) VALUES (?, ?, ?, 1)",
                        (project_id, data["source_locale"], validation.LOCALE_NAMES[data["source_locale"]]),
                    )
                    for code in data["target_locales"]:
                        db.execute(
                            "INSERT INTO locales (project_id, code, name, is_source) VALUES (?, ?, ?, 0)",
                            (project_id, code, validation.LOCALE_NAMES[code]),
                        )
                    db.execute(
                        "INSERT INTO activity (org_id, project_id, user_id, action, detail) VALUES (?, ?, ?, ?, ?)",
                        (
                            g.user["org_id"],
                            project_id,
                            g.user["id"],
                            "created",
                            f"project {data['slug']} · {len(data['target_locales'])} target language(s)",
                        ),
                    )
            except sqlite3.IntegrityError:
                errors["slug"] = "That slug is already used by another project in this workspace."
                status = 400
            else:
                flash(f"Project “{data['name']}” created. Add your first source string next.", "success")
                return redirect(url_for("projects.detail", project_id=project_id))

    return (
        render_template(
            "project_new.html",
            values=values,
            errors=errors,
            locale_names=validation.LOCALE_NAMES,
        ),
        status,
    )


@bp.get("/<int:project_id>")
@login_required
def detail(project_id: int):
    db = get_db()
    project = load_project(db, project_id)
    summary = queries.project_summary(db, project)
    matrix = queries.string_state_matrix(db, project_id)
    strings = queries.project_strings(db, project_id)
    return render_template(
        "project_detail.html",
        project=project,
        summary=summary,
        matrix=matrix,
        strings=strings[:12],
        total_strings=len(strings),
    )


@bp.get("/<int:project_id>/strings")
@login_required
def strings(project_id: int):
    db = get_db()
    project = load_project(db, project_id)
    search = (request.args.get("q") or "").strip()
    rows = queries.project_strings(db, project_id, search or None)
    summary = queries.project_summary(db, project)
    return render_template(
        "strings.html",
        project=project,
        summary=summary,
        strings=rows,
        matrix=queries.string_state_matrix(db, project_id),
        search=search,
        total_strings=summary["strings"],
    )


@bp.route("/<int:project_id>/strings/new", methods=("GET", "POST"))
@login_required
def string_new(project_id: int):
    db = get_db()
    project = load_project(db, project_id)
    values = {"msgid": "", "source_text": "", "context": "", "developer_comment": ""}
    errors: dict[str, str] = {}
    status = 200

    if request.method == "POST":
        data, errors = validation.validate_string_form(request.form)
        values = data
        status = 400 if errors else 200
        if not errors:
            try:
                with db:
                    cursor = db.execute(
                        "INSERT INTO source_strings (project_id, msgid, source_text, context, developer_comment) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (
                            project_id,
                            data["msgid"],
                            data["source_text"],
                            data["context"],
                            data["developer_comment"],
                        ),
                    )
                    string_id = cursor.lastrowid
                    db.execute(
                        "INSERT INTO activity (org_id, project_id, user_id, action, detail) VALUES (?, ?, ?, ?, ?)",
                        (
                            g.user["org_id"],
                            project_id,
                            g.user["id"],
                            "added",
                            f"string {data['msgid']} in {project['slug']}",
                        ),
                    )
            except sqlite3.IntegrityError:
                errors["msgid"] = "This project already has a string with that message id."
                status = 400
            else:
                flash(f"String “{data['msgid']}” added to {project['name']}.", "success")
                return redirect(
                    url_for("projects.string_detail", project_id=project_id, string_id=string_id)
                )

    return (
        render_template(
            "string_new.html", project=project, values=values, errors=errors
        ),
        status,
    )


def _translations_for_string(db: sqlite3.Connection, project_id: int, string_id: int) -> list[dict]:
    rows = db.execute(
        """
        SELECT l.code, l.name, COALESCE(t.text, '') AS text, COALESCE(t.state, 'untranslated') AS state,
               t.updated_at
        FROM locales l
        LEFT JOIN translations t ON t.locale_id = l.id AND t.string_id = ?
        WHERE l.project_id = ? AND l.is_source = 0
        ORDER BY l.code
        """,
        (string_id, project_id),
    ).fetchall()
    result = []
    for row in rows:
        state = row["state"] if (row["text"] or "").strip() else "untranslated"
        result.append(
            {
                "code": row["code"],
                "name": row["name"],
                "text": row["text"],
                "state": state,
                "updated_at": row["updated_at"],
            }
        )
    return result


@bp.get("/<int:project_id>/strings/<int:string_id>")
@login_required
def string_detail(project_id: int, string_id: int):
    db = get_db()
    project = load_project(db, project_id)
    row = db.execute(
        "SELECT * FROM source_strings WHERE id = ? AND project_id = ?", (string_id, project_id)
    ).fetchone()
    if row is None:
        abort(404)
    return render_template(
        "string_detail.html",
        project=project,
        string=row,
        translations=_translations_for_string(db, project_id, string_id),
        can_review=g.user["role"] in transitions.REVIEW_ROLES,
    )


@bp.get("/<int:project_id>/translate/<code>")
@login_required
def translate(project_id: int, code: str):
    db = get_db()
    project = load_project(db, project_id)
    locale = load_target_locale(db, project_id, code)
    state_filter = (request.args.get("state") or "all").strip()
    if state_filter not in STATE_FILTERS:
        state_filter = "all"
    rows = queries.workbench_rows(db, project_id, code)
    counts = queries.state_counts(rows)
    if state_filter != "all":
        rows = [row for row in rows if row["state"] == state_filter]
    return render_template(
        "translate.html",
        project=project,
        locale=locale,
        progress=queries.locale_progress(db, project_id, code),
        rows=rows,
        counts=counts,
        state_filter=state_filter,
        can_review=g.user["role"] in transitions.REVIEW_ROLES,
        all_locales=queries.project_locale_progress(db, project_id),
    )


@bp.post("/<int:project_id>/translate/<code>/save")
@login_required
def save_translation_form(project_id: int, code: str):
    """Form fallback so the workbench still saves without JavaScript."""
    db = get_db()
    project = load_project(db, project_id)
    load_target_locale(db, project_id, code)
    string_id = request.form.get("string_id", type=int)
    if not string_id:
        abort(400, description="A string id is required to save a translation.")
    try:
        result = translation_service.save_translation(
            db,
            org_id=g.user["org_id"],
            project_id=project_id,
            string_id=string_id,
            locale_code=code,
            text=request.form.get("text") or "",
            requested_state=(request.form.get("state") or "translated").strip(),
            user=g.user,
        )
    except transitions.TransitionError as exc:
        flash(str(exc), "error")
    else:
        state_label = transitions.STATE_LABELS[result["state"]].lower()
        flash(
            f"{result['msgid']} saved as {state_label} — {result['progress']['percent']}% of "
            f"{project['name']} {result['locale_name']} is translated.",
            "success",
        )
    return redirect(url_for("projects.translate", project_id=project_id, code=code))
