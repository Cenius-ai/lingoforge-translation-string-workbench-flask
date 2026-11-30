"""JSON endpoint used by the workbench editor.

The fetch call carries the CSRF token in ``X-CSRF-Token`` (checked globally by the
csrf before_request hook), so the JSON path is protected exactly like a form post.
"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from db import get_db

from . import transitions, translation_service
from .auth import login_required

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.post("/translations/<int:string_id>/<code>")
@login_required
def save_translation(string_id: int, code: str):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"ok": False, "error": "Send a JSON object with text and state."}), 400

    text = payload.get("text")
    state = payload.get("state")
    if not isinstance(text, str):
        return jsonify({"ok": False, "error": "The text field must be a string."}), 400
    if state is not None and not isinstance(state, str):
        return jsonify({"ok": False, "error": "The state field must be a string."}), 400

    db = get_db()
    try:
        result = translation_service.save_translation(
            db,
            org_id=g.user["org_id"],
            string_id=string_id,
            locale_code=code,
            text=text,
            requested_state=state,
            user=g.user,
        )
    except transitions.TransitionError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 409

    return jsonify({"ok": True, **result})
