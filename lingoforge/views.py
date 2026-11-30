"""Public shell routes: the dashboard and a health probe."""

from __future__ import annotations

from flask import Blueprint, g, redirect, render_template, url_for

from db import get_db

from . import queries
from .auth import login_required

bp = Blueprint("views", __name__)


@bp.get("/")
@login_required
def dashboard():
    db = get_db()
    return render_template(
        "dashboard.html",
        kpis=queries.org_kpis(db, g.user["org_id"]),
        projects=queries.org_projects(db, g.user["org_id"]),
        activity=queries.recent_activity(db, g.user["org_id"]),
    )


@bp.get("/favicon.ico")
def favicon():
    return redirect(url_for("static", filename="favicon.svg"), code=301)


@bp.get("/health")
def health():
    return "ok", 200, {"Content-Type": "text/plain; charset=utf-8"}
