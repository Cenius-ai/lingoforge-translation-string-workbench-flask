"""Authentication and authorization.

Identity lives in the signed session cookie (HttpOnly, SameSite=Lax, Secure off for
http previews). Every gated route re-reads the user row on each request, so a
revoked or deleted account loses access immediately. Login is throttled per client
address and per identity using SQLite counters.
"""

from __future__ import annotations

import time
from functools import wraps

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from db import get_db

from .csrf import rotate_token
from .security import safe_next_url

bp = Blueprint("auth", __name__)

ROLE_RANK = {"translator": 1, "manager": 2, "admin": 3}
DEMO_EMAIL = "cenius@cenius.ai"


def load_user() -> None:
    """before_request hook: attach the signed-in user (or None) to ``g``."""
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
        return
    row = get_db().execute(
        "SELECT u.id, u.org_id, u.email, u.username, u.display_name, u.role, o.name AS org_name, o.slug AS org_slug "
        "FROM users u JOIN orgs o ON o.id = u.org_id WHERE u.id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        session.clear()
        g.user = None
        return
    g.user = row


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.method in ("GET", "HEAD"):
                return redirect(
                    url_for("auth.login", next=request.full_path.rstrip("?"), expired=1)
                )
            abort(401)
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles: str):
    """Gate an action on the caller's role, re-checked server-side on every request."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                if request.method in ("GET", "HEAD"):
                    return redirect(
                        url_for("auth.login", next=request.full_path.rstrip("?"), expired=1)
                    )
                abort(401)
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def _throttle(db, key: str, limit: int, window_seconds: int) -> bool:
    """Record an attempt inside the current window; return False once over the limit."""
    window = int(time.time() // window_seconds)
    db.execute("DELETE FROM login_attempts WHERE window_start < ?", (window - 1,))
    db.execute(
        "INSERT INTO login_attempts (key, window_start, count) VALUES (?, ?, 1) "
        "ON CONFLICT (key, window_start) DO UPDATE SET count = count + 1",
        (key, window),
    )
    db.commit()
    row = db.execute(
        "SELECT count FROM login_attempts WHERE key = ? AND window_start = ?", (key, window)
    ).fetchone()
    return (row["count"] if row else 0) <= limit


def _allowed_to_try(db, identity: str) -> bool:
    limit = current_app.config["LOGIN_MAX_ATTEMPTS"]
    window = current_app.config["LOGIN_WINDOW_SECONDS"]
    per_ip = _throttle(db, f"ip:{request.remote_addr or 'unknown'}", limit * 3, window)
    per_identity = _throttle(db, f"identity:{identity.lower() or 'blank'}", limit, window)
    return per_ip and per_identity


def _establish_session(user) -> None:
    session.clear()
    session["user_id"] = user["id"]
    session.permanent = True
    rotate_token()


@bp.get("/login")
def login():
    if g.user is not None:
        return redirect(url_for("views.dashboard"))
    return render_template(
        "login.html",
        error=None,
        identity="",
        next_url=safe_next_url(request.args.get("next")),
        demo_email=DEMO_EMAIL,
    )


@bp.post("/login")
def login_submit():
    if g.user is not None:
        return redirect(url_for("views.dashboard"))

    db = get_db()
    identity = (request.form.get("email") or "").strip()
    password = request.form.get("password") or ""
    next_url = safe_next_url(request.values.get("next"))
    status = 200
    error = None

    if not _allowed_to_try(db, identity):
        error = "Too many sign-in attempts. Wait a few minutes and try again."
        status = 429
    elif not identity or not password:
        error = "Enter your email (or username) and password."
        status = 400
    else:
        user = db.execute(
            "SELECT * FROM users WHERE lower(email) = ? OR lower(username) = ?",
            (identity.lower(), identity.lower()),
        ).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            # One generic message: never reveal which half of the credential was wrong.
            error = "That email or password is not correct."
            status = 401
        else:
            _establish_session(user)
            return redirect(next_url or url_for("views.dashboard"))

    return (
        render_template(
            "login.html",
            error=error,
            identity=identity,
            next_url=next_url,
            demo_email=DEMO_EMAIL,
        ),
        status,
    )


@bp.post("/login/demo")
def login_demo():
    """One-click sign-in for the seeded demo workspace account (preview convenience)."""
    if not current_app.config.get("DEMO_QUICK_LOGIN", True):
        abort(404)
    db = get_db()
    if not _allowed_to_try(db, DEMO_EMAIL):
        return (
            render_template(
                "login.html",
                error="Too many sign-in attempts. Wait a few minutes and try again.",
                identity="",
                next_url=None,
                demo_email=DEMO_EMAIL,
            ),
            429,
        )
    user = db.execute("SELECT * FROM users WHERE lower(email) = ?", (DEMO_EMAIL,)).fetchone()
    if user is None:
        flash("The demo account is missing. Run `python3 -m seed` to restore it.", "error")
        return redirect(url_for("auth.login"))
    _establish_session(user)
    return redirect(safe_next_url(request.values.get("next")) or url_for("views.dashboard"))


@bp.post("/logout")
def logout():
    session.clear()
    flash("Signed out. Your session cookie was discarded.", "success")
    return redirect(url_for("auth.login"))


def init_app(app) -> None:
    app.before_request(load_user)
