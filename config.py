"""Runtime configuration for the Lingoforge workbench.

Secrets are never literals in this repository. ``SESSION_SECRET`` is read from the
environment (install.sh writes one into the gitignored ``.env``). When neither the
environment nor ``.env`` supplies one, the app mints a random secret once and
persists it to ``instance/.session_secret``: a fresh clone still boots with zero
configuration, and the signing key is never a value an attacker could know.
"""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
SECRET_FILE = PROJECT_ROOT / "instance" / ".session_secret"
ENV_FILE = PROJECT_ROOT / ".env"
PLACEHOLDER_SECRETS = {"", "change-me", "changeme", "dev-secret", "your-secret-here"}


def load_dotenv(path: Path | None = None) -> None:
    """Populate ``os.environ`` from a plain KEY=VALUE .env file (no dependency)."""
    dotenv = path or ENV_FILE
    if not dotenv.is_file():
        return
    for raw_line in dotenv.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def resolve_session_secret() -> str:
    """Return a usable session secret, generating and persisting one if needed."""
    load_dotenv()
    configured = os.environ.get("SESSION_SECRET", "").strip()
    if configured and configured.lower() not in PLACEHOLDER_SECRETS:
        return configured

    if SECRET_FILE.is_file():
        stored = SECRET_FILE.read_text(encoding="utf-8").strip()
        if stored:
            return stored

    SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_hex(32)
    SECRET_FILE.write_text(generated, encoding="utf-8")
    try:
        SECRET_FILE.chmod(0o600)
    except OSError:
        # Some filesystems refuse chmod; the file still sits outside source control.
        pass
    return generated


def resolve_database_path() -> str:
    """Absolute SQLite path; defaults to a file next to the app, never a server DB."""
    load_dotenv()
    configured = os.environ.get("LINGOFORGE_DB", "").strip()
    path = Path(configured) if configured else PROJECT_ROOT / "lingoforge.db"
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


class Config:
    """Flask configuration object consumed by ``create_app``."""

    DB_PATH = resolve_database_path()
    SESSION_SECRET = resolve_session_secret()

    # Sessions travel over plain http in local previews: never set the Secure flag,
    # it silently drops the cookie and walls every gated route.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_NAME = "lingoforge_session"
    PERMANENT_SESSION_LIFETIME = timedelta(days=14)

    MAX_CONTENT_LENGTH = 512 * 1024

    # Schema + demo data are created on the normal boot path so the first run is populated.
    SEED_ON_BOOT = True

    # Login throttling: per-identity and per-IP windows, stored in SQLite.
    LOGIN_MAX_ATTEMPTS = 8
    LOGIN_WINDOW_SECONDS = 300

    EXPORT_TIMEZONE = "UTC"
