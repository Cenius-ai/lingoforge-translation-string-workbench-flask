#!/bin/sh
# Lingoforge install: project dependencies, a generated session secret, schema + demo
# seed. Never installs system packages, never prompts, never starts the server.
# POSIX sh on purpose so `sh install.sh` works on any machine.
set -eu
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

# Install with pip only. Three invocation shapes cover venvs, user-scoped installs and
# PEP 668 "externally managed" system pythons (the flag needs pip >= 23, which is why
# packaging tools are upgraded first).
pip_install() {
  if "$PYTHON" -m pip install --quiet --disable-pip-version-check "$@" 2>/dev/null; then
    return 0
  fi
  if "$PYTHON" -m pip install --quiet --disable-pip-version-check --user "$@" 2>/dev/null; then
    return 0
  fi
  "$PYTHON" -m pip install --quiet --disable-pip-version-check --break-system-packages "$@"
}

echo "==> Upgrading packaging tools"
pip_install --upgrade pip setuptools wheel || echo "    (keeping the packaged pip)"

echo "==> Installing dependencies from requirements.txt"
pip_install -r requirements.txt

if [ ! -f .env ]; then
  echo "==> Writing .env with a freshly generated SESSION_SECRET"
  SECRET="$("$PYTHON" -c 'import secrets; print(secrets.token_hex(32))')"
  {
    printf 'SESSION_SECRET=%s\n' "$SECRET"
    printf 'PORT=5000\n'
    printf 'LINGOFORGE_DB=lingoforge.db\n'
  } > .env
  chmod 600 .env 2>/dev/null || true
else
  echo "==> Reusing existing .env"
  if ! grep -q '^SESSION_SECRET=..' .env 2>/dev/null; then
    SECRET="$("$PYTHON" -c 'import secrets; print(secrets.token_hex(32))')"
    printf 'SESSION_SECRET=%s\n' "$SECRET" >> .env
  fi
fi

echo "==> Checking that the runtime dependencies import"
"$PYTHON" -c "import flask, werkzeug; from importlib.metadata import version; print('    flask', version('flask'), '/ werkzeug', version('werkzeug'))"
"$PYTHON" -c "import pytest" 2>/dev/null || echo "    (pytest is not importable; the test suite needs it)"

echo "==> Creating the SQLite schema and seeding the demo workspace"
"$PYTHON" -m seed

echo "==> Import self-check"
"$PYTHON" -c "import app; print('app imports cleanly')"

cat <<'EOF'

Setup complete. Start the workbench with one command:

  sh run.sh            # or: python3 app.py

Then open the printed address and sign in with the demo account from README.md.
EOF
