"""Lingoforge — translation string workbench.

Application factory: builds the Flask app, hardens responses, registers blueprints
and guarantees that the schema plus demo content exist before the first request.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from flask import Flask, g, jsonify, render_template, request

import db as db_module
from config import PROJECT_ROOT, Config

from . import api, auth, csrf, exports, projects, security, transitions, views

log = logging.getLogger("lingoforge")


def create_app(config_overrides: dict | None = None, *, bootstrap: bool = True) -> Flask:
    app = Flask(
        __name__,
        static_folder=str(PROJECT_ROOT / "static"),
        template_folder=str(PROJECT_ROOT / "templates"),
    )
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
    # Flask signs sessions with SECRET_KEY; SESSION_SECRET is the env-facing name.
    app.config["SECRET_KEY"] = app.config.get("SECRET_KEY") or app.config["SESSION_SECRET"]
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("No session secret is configured.")

    db_module.init_app(app)
    csrf.init_app(app)
    security.init_app(app)
    auth.init_app(app)

    if bootstrap:
        bootstrap_database(app)

    app.register_blueprint(auth.bp)
    app.register_blueprint(views.bp)
    app.register_blueprint(projects.bp)
    app.register_blueprint(api.bp)
    app.register_blueprint(exports.bp)

    register_template_helpers(app)
    register_error_handlers(app)
    return app


def bootstrap_database(app: Flask) -> None:
    """Create missing tables and, on an empty database, load the demo workspace."""
    db_module.ensure_schema(app.config["DB_PATH"])
    if not app.config.get("SEED_ON_BOOT", True):
        return
    from .seed_data import seed_if_empty

    inserted = seed_if_empty(app.config["DB_PATH"])
    if inserted:
        log.info("seeded demo workspace in %s", app.config["DB_PATH"])


def _palette_projects() -> list:
    if g.get("user") is None:
        return []
    return db_module.get_db().execute(
        "SELECT id, name, slug FROM projects WHERE org_id = ? ORDER BY name", (g.user["org_id"],)
    ).fetchall()


def _palette_locales() -> dict:
    if g.get("user") is None:
        return {}
    rows = db_module.get_db().execute(
        """
        SELECT l.project_id, l.code, l.name
        FROM locales l
        JOIN projects p ON p.id = l.project_id
        WHERE p.org_id = ? AND l.is_source = 0
        ORDER BY l.code
        """,
        (g.user["org_id"],),
    ).fetchall()
    grouped: dict[int, list] = {}
    for row in rows:
        grouped.setdefault(row["project_id"], []).append(row)
    return grouped


def register_template_helpers(app: Flask) -> None:
    app.jinja_env.globals["STATE_LABELS"] = transitions.STATE_LABELS
    app.jinja_env.globals["current_year"] = lambda: datetime.now(timezone.utc).year
    app.jinja_env.filters["human_time"] = human_time

    @app.context_processor
    def inject_palette():
        """The ⌘K list is server-rendered so the palette works without fetching."""
        return {"palette_projects": _palette_projects(), "palette_locales": _palette_locales()}


def human_time(value: str | None) -> str:
    """Render a stored UTC stamp as a short human phrase."""
    if not value:
        return "—"
    try:
        then = datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return str(value)
    seconds = (datetime.now(timezone.utc) - then).total_seconds()
    if seconds < 90:
        return "just now"
    minutes = seconds / 60
    if minutes < 60:
        return f"{int(minutes)} min ago"
    hours = minutes / 60
    if hours < 24:
        return f"{int(hours)} h ago"
    days = int(hours / 24)
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    return then.strftime("%d %b %Y")


def register_error_handlers(app: Flask) -> None:
    def wants_json() -> bool:
        return request.path.startswith("/api/")

    def render_error(code: int, title: str, message: str):
        if wants_json():
            return jsonify({"ok": False, "error": title, "message": message}), code
        return render_template("error.html", code=code, title=title, message=message), code

    @app.errorhandler(400)
    def bad_request(error):
        description = getattr(error, "description", None) or "Send a complete, valid request."
        return render_error(400, "Bad request", description)

    @app.errorhandler(401)
    def unauthorized(_error):
        return render_error(401, "Sign in required", "Sign in to open this page.")

    @app.errorhandler(403)
    def forbidden(_error):
        return render_error(403, "Not allowed", "Your role does not cover this action.")

    @app.errorhandler(404)
    def not_found(_error):
        return render_error(
            404,
            "Not found",
            "That page does not exist in this workspace. Check the address or head back to the workbench.",
        )

    @app.errorhandler(413)
    def too_large(_error):
        return render_error(413, "Payload too large", "That request body is bigger than this app accepts.")

    @app.errorhandler(500)
    def server_error(error):
        app.logger.exception("unhandled error: %s", error)
        return render_error(500, "Something broke", "The workbench hit an unexpected error. Try again.")
