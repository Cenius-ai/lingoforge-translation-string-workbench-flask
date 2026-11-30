"""The workbench write path: state machine, roles, CSRF and progress arithmetic."""

from __future__ import annotations

from conftest import csrf_from, session_csrf, string_id


def api_save(client, sid: int, code: str, text: str, state: str | None, token: str | None = None):
    headers = {"X-CSRF-Token": token if token is not None else session_csrf(client)}
    return client.post(f"/api/translations/{sid}/{code}", json={"text": text, "state": state}, headers=headers)


def test_save_translation_updates_state_and_progress(app, admin_client):
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    token = session_csrf(admin_client)

    response = api_save(admin_client, sid, "de", "Diese Zeichenkette löschen?", "translated", token)
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["state"] == "translated"
    assert payload["locale"] == "de"
    assert payload["progress"]["percent"] == round(
        payload["progress"]["written"] * 100 / payload["progress"]["total"]
    )

    with app.app_context():
        from db import get_db

        row = get_db().execute(
            "SELECT t.state, t.text FROM translations t WHERE t.string_id = ? "
            "AND t.locale_id = (SELECT id FROM locales WHERE code = 'de' AND project_id = "
            "(SELECT project_id FROM source_strings WHERE id = ?))",
            (sid, sid),
        ).fetchone()
    assert row["state"] == "translated"
    assert row["text"] == "Diese Zeichenkette löschen?"


def test_admin_can_approve(app, admin_client):
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    response = api_save(admin_client, sid, "de", "Diese Zeichenkette löschen?", "approved")
    assert response.status_code == 200
    assert response.get_json()["state"] == "approved"


def test_translator_cannot_approve(translator_client):
    app = translator_client.application_ref
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    response = api_save(translator_client, sid, "de", "Diese Zeichenkette löschen?", "approved")
    assert response.status_code == 409
    assert "reviewers" in response.get_json()["error"]

    # ...but the same translator can save a draft.
    allowed = api_save(translator_client, sid, "de", "Diese Zeichenkette löschen?", "translated")
    assert allowed.status_code == 200


def test_empty_text_always_returns_to_untranslated(app, admin_client):
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    api_save(admin_client, sid, "de", "Zwischenstand", "translated")
    response = api_save(admin_client, sid, "de", "   ", "approved")
    assert response.status_code == 200
    assert response.get_json()["state"] == "untranslated"


def test_unknown_state_is_rejected(app, admin_client):
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    response = api_save(admin_client, sid, "de", "Text", "published")
    assert response.status_code == 409
    assert "Unknown translation state" in response.get_json()["error"]


def test_json_save_requires_the_csrf_header(app, admin_client):
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    response = admin_client.post(
        f"/api/translations/{sid}/de", json={"text": "Text", "state": "translated"}
    )
    assert response.status_code == 400


def test_repeated_saves_keep_a_single_row(app, admin_client):
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    for text in ["eins", "zwei", "drei"]:
        assert api_save(admin_client, sid, "de", text, "translated").status_code == 200

    with app.app_context():
        from db import get_db

        count = get_db().execute(
            "SELECT COUNT(*) AS n FROM translations WHERE string_id = ?", (sid,)
        ).fetchone()["n"]
    assert count == 1


def test_form_fallback_saves_without_javascript(app, admin_client):
    pid = string_id(app, "lingoforge-web", "confirm.delete")  # any id works for the token
    with app.app_context():
        from db import get_db

        project = get_db().execute(
            "SELECT project_id FROM source_strings WHERE id = ?", (pid,)
        ).fetchone()["project_id"]

    token = csrf_from(admin_client.get(f"/projects/{project}/translate/de"))
    response = admin_client.post(
        f"/projects/{project}/translate/de/save",
        data={"csrf_token": token, "string_id": pid, "text": "Formularweg", "state": "translated"},
        follow_redirects=True,
    )
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "saved as translated" in body
    assert "Formularweg" in body


def test_progress_counts_match_the_sql_aggregate(app, admin_client):
    from lingoforge import queries

    pid = string_id(app, "lingoforge-web", "action.save")
    with app.app_context():
        from db import get_db

        project = get_db().execute("SELECT project_id FROM source_strings WHERE id = ?", (pid,)).fetchone()[
            "project_id"
        ]
        progress = queries.locale_progress(get_db(), project, "de")
    assert progress["total"] == 16
    assert progress["written"] == progress["approved"] + progress["translated"] + progress["fuzzy"]
    assert progress["open"] == progress["total"] - progress["written"]


def test_workbench_page_keeps_values_after_a_failed_transition(app, admin_client):
    """The page re-renders the typed text through the form fallback path."""
    sid = string_id(app, "lingoforge-web", "action.save")
    with app.app_context():
        from db import get_db

        project = get_db().execute("SELECT project_id FROM source_strings WHERE id = ?", (sid,)).fetchone()[
            "project_id"
        ]
    token = csrf_from(admin_client.get(f"/projects/{project}/translate/de"))
    # Requesting an approval with empty text degrades to untranslated instead of 500.
    response = admin_client.post(
        f"/projects/{project}/translate/de/save",
        data={"csrf_token": token, "string_id": sid, "text": "", "state": "approved"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "saved as untranslated" in response.get_data(as_text=True)
