#!/bin/sh
# Start the Lingoforge workbench in the foreground on 0.0.0.0:$PORT (default 5000).
set -eu
cd "$(dirname "$0")"
exec "${PYTHON:-python3}" app.py
