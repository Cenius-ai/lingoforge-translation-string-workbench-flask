"""Response hardening: CSP, clickjacking and sniffing defences, plus URL helpers."""

from __future__ import annotations

from flask import Flask

# Every script and stylesheet lives in /static, so a same-origin CSP needs no inline
# allowances for scripts. Style attributes are permitted because progress meters and
# density tweaks are expressed with them, never with executable content.
CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "base-uri 'self'",
        "form-action 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "script-src 'self'",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "object-src 'none'",
    ]
)


def safe_next_url(value: str | None) -> str | None:
    """Only accept same-site absolute paths, so ``?next=`` cannot become an open redirect."""
    if not value:
        return None
    candidate = value.strip()
    if not candidate.startswith("/") or candidate.startswith("//") or "\\" in candidate:
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in candidate):
        return None
    return candidate


def init_app(app: Flask) -> None:
    @app.after_request
    def add_security_headers(response):
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if response.mimetype in ("application/json", "text/csv", "text/plain"):
            response.headers["Cache-Control"] = "no-store"
        return response
