"""CRUD on projects and source strings, including the validation paths."""

from __future__ import annotations

from conftest import csrf_from, project_id


def create_project(client, **fields):
    token = csrf_from(client.get("/projects/new"))
    payload = {
        "csrf_token": token,
        "name": fields.get("name", "Payments Portal"),
        "slug": fields.get("slug", ""),
        "description": fields.get("description", "Checkout and invoice strings."),
        "source_locale": fields.get("source_locale", "en"),
        "target_locales": fields.get("target_locales", ["de", "fr"]),
    }
    return client.post("/projects/new", data=payload)


def test_create_project_persists_and_redirects_to_detail(admin_client, app):
    response = create_project(admin_client, name="Payments Portal", slug="payments-portal")
    assert response.status_code == 302

    detail = admin_client.get(response.headers["Location"])
    assert detail.status_code == 200
    assert "Payments Portal" in detail.get_data(as_text=True)

    with app.app_context():
        from db import get_db

        project = get_db().execute(
            "SELECT * FROM projects WHERE slug = ?", ("payments-portal",)
        ).fetchone()
        locales = get_db().execute(
            "SELECT code, is_source FROM locales WHERE project_id = ? ORDER BY code", (project["id"],)
        ).fetchall()
    assert project["name"] == "Payments Portal"
    assert [(row["code"], row["is_source"]) for row in locales] == [("de", 0), ("en", 1), ("fr", 0)]


def test_create_project_derives_slug_when_blank(admin_client, app):
    response = create_project(admin_client, name="Android Client", slug="")
    assert response.status_code == 302
    with app.app_context():
        from db import get_db

        row = get_db().execute("SELECT slug FROM projects WHERE name = ?", ("Android Client",)).fetchone()
    assert row["slug"] == "android-client"


def test_create_project_requires_a_target_language(admin_client):
    response = create_project(admin_client, name="Empty Targets", target_locales=[])
    body = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Pick at least one target language." in body
    assert "Empty Targets" in body  # the typed value survives the error


def test_duplicate_slug_is_rejected(admin_client):
    response = create_project(admin_client, name="Another Web App", slug="lingoforge-web")
    body = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "already used by another project" in body


def test_invalid_slug_characters_are_rejected(admin_client):
    response = create_project(admin_client, name="Bad Slug", slug="Bad Slug!")
    assert response.status_code == 400
    assert "lowercase letters, digits and single dashes" in response.get_data(as_text=True)


def test_create_string_persists_and_opens_detail(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    token = csrf_from(admin_client.get(f"/projects/{pid}/strings/new"))
    response = admin_client.post(
        f"/projects/{pid}/strings/new",
        data={
            "csrf_token": token,
            "msgid": "action.invite",
            "source_text": "Invite a teammate",
            "context": "Workspace header",
            "developer_comment": "Appears next to the member list.",
        },
    )
    assert response.status_code == 302

    detail = admin_client.get(response.headers["Location"]).get_data(as_text=True)
    assert "action.invite" in detail
    assert "Invite a teammate" in detail

    with app.app_context():
        from db import get_db

        row = get_db().execute(
            "SELECT * FROM source_strings WHERE project_id = ? AND msgid = ?", (pid, "action.invite")
        ).fetchone()
    assert row["source_text"] == "Invite a teammate"
    assert row["context"] == "Workspace header"


def test_new_string_appears_in_the_workbench(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    token = csrf_from(admin_client.get(f"/projects/{pid}/strings/new"))
    admin_client.post(
        f"/projects/{pid}/strings/new",
        data={"csrf_token": token, "msgid": "toast.deleted", "source_text": "String deleted"},
    )
    body = admin_client.get(f"/projects/{pid}/translate/de").get_data(as_text=True)
    assert "toast.deleted" in body
    assert "String deleted" in body


def test_string_validation_errors(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    token = csrf_from(admin_client.get(f"/projects/{pid}/strings/new"))

    bad_msgid = admin_client.post(
        f"/projects/{pid}/strings/new",
        data={"csrf_token": token, "msgid": "has spaces", "source_text": "Hello"},
    )
    assert bad_msgid.status_code == 400
    assert "Message ids start with a letter or digit" in bad_msgid.get_data(as_text=True)

    blank_text = admin_client.post(
        f"/projects/{pid}/strings/new",
        data={"csrf_token": token, "msgid": "valid.msgid", "source_text": "   "},
    )
    assert blank_text.status_code == 400
    assert "Add the source text" in blank_text.get_data(as_text=True)

    duplicate = admin_client.post(
        f"/projects/{pid}/strings/new",
        data={"csrf_token": token, "msgid": "action.save", "source_text": "Save translation"},
    )
    assert duplicate.status_code == 400
    assert "already has a string with that message id" in duplicate.get_data(as_text=True)


def test_writes_require_csrf(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    response = admin_client.post(
        f"/projects/{pid}/strings/new",
        data={"msgid": "no.token", "source_text": "No CSRF"},
    )
    assert response.status_code == 400
