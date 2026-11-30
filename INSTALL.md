# Installing Lingoforge

Lingoforge is a Flask application with one dependency set (`requirements.txt`) and an
embedded SQLite database. Nothing else is required: no Redis, no Postgres, no Node
toolchain, no frontend build.

## Prerequisites

- Python **3.11** (3.10+ works) with `pip` and the `sqlite3` module (stdlib).
- A POSIX shell for `install.sh` / `run.sh`.

`sqlite3` ships with CPython, so no system package is needed. Lingoforge never installs
system packages and never runs `sudo`.

## 1. Install dependencies and seed the demo workspace

```bash
sh install.sh
```

This one command:

1. upgrades `pip`/`setuptools`/`wheel` for the interpreter it runs under;
2. installs `requirements.txt` (`Flask`, `Werkzeug`, `pytest`);
3. writes `.env` with a freshly generated `SESSION_SECRET` (and `PORT=5000`,
   `LINGOFORGE_DB=lingoforge.db`) if `.env` does not exist yet;
4. creates the SQLite schema and seeds the demo workspace idempotently;
5. imports the app once as a self-check.

It exits without starting the server. Running it twice is safe: dependencies are
already satisfied and the seed uses check-then-insert.

## 2. Seed (separate step if you skipped install.sh)

```bash
python3 -m seed
```

Idempotent and non-interactive. It creates the tables if they are missing, inserts the
two demo workspaces, four accounts, four projects, all source strings and translations,
and records the recent activity feed. It prints a one-line summary and exits — it never
starts the HTTP server.

## 3. Run it

```bash
sh run.sh          # exec python3 app.py -> 0.0.0.0:${PORT:-5000}
```

or explicitly:

```bash
PORT=5000 python3 app.py
```

Open <http://localhost:5000> and sign in with the demo account:

| Email | Password |
| --- | --- |
| cenius@cenius.ai | cenius |

The first boot on a fresh clone creates the database and seeds it automatically, so a
bare `python3 app.py` also works without running the seed step first.

## 4. Run the tests

```bash
python3 -m pytest
```

The suite uses temporary SQLite files per test; it needs no network and no external
service.

## Configuration

| Variable | Default | Notes |
| --- | --- | --- |
| `SESSION_SECRET` | generated, persisted to `instance/.session_secret` | set a long random value in production (or let `install.sh` write one) |
| `PORT` | `5000` | the server always binds `0.0.0.0` |
| `LINGOFORGE_DB` | `lingoforge.db` | relative path, created on first boot |

Copy `.env.example` to `.env` for a starting point. `.env` is gitignored.

## Production notes

- Terminate TLS in front of the app and set `SESSION_COOKIE_SECURE=True` in your own
  config overlay once https is in place (it is off by default so local http works).
- Run behind a process manager, for example
  `gunicorn --bind 0.0.0.0:5000 --workers 2 'app:app'` (add `gunicorn` to your own
  requirements if you use it).
- SQLite in WAL mode handles the read-heavy workbench well; for many concurrent
  writers, point `LINGOFORGE_DB` at a file on fast local disk.
- Remove or re-password the demo accounts before exposing the instance.

## Troubleshooting

- **`Address already in use`** — another process holds the port; `PORT=5055 python3 app.py`.
- **Sign-in bounces back to the login page** — the session cookie needs a stable
  `SESSION_SECRET`; check that `.env` or `instance/.session_secret` exists and is
  readable by the user running the server.
- **Empty dashboard** — run `python3 -m seed`; it only inserts what is missing.
