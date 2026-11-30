"""CSRF protection for form posts and the JSON save endpoint.

A per-session token is minted lazily and accepted either as a hidden form field or
as the ``X-CSRF-Token`` header (the workbench's fetch calls use the header).
"""

from __future__ import annotations

import hmac
import secrets

from flask import Flask, abort, request, session

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def rotate_token() -> str:
    """Issue a fresh token (called after a successful sign-in)."""
    token = secrets.token_urlsafe(32)
    session["csrf_token"] = token
    return token


def _submitted_token() -> str:
    header = request.headers.get("X-CSRF-Token")
    if header:
        return header.strip()
    return (request.form.get("csrf_token") or "").strip()


def validate_request() -> None:
    if request.method in SAFE_METHODS:
        return
    expected = session.get("csrf_token")
    if not expected or not hmac.compare_digest(_submitted_token(), expected):
        abort(400, description="Your form session expired. Reload the page and try again.")


def init_app(app: Flask) -> None:
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.before_request(validate_request)
