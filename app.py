"""WSGI entrypoint for the Lingoforge workbench.

Run it with ``python3 app.py`` (honours $PORT, binds 0.0.0.0) or with
``flask --app app run --host 0.0.0.0 --port 5000``.
"""

from __future__ import annotations

import logging
import os

from lingoforge import create_app

app = create_app()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    port = int(os.environ.get("PORT", "5000"))
    print(f"Lingoforge workbench listening on 0.0.0.0:{port}", flush=True)
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
