"""Tenant isolation: a second workspace can never read or write the first one's data."""

from __future__ import annotations

from conftest import csrf_from, login, project_id, session_csrf, string_id


def other_tenant_client(app):
    client = app.test_client()
    assert login(client, identity="ines@northwind.example", password="northwind").status_code == 302
    return client


def test_dashboard_only_shows_the_signed_in_workspace(app, admin_client):
    other = other_tenant_client(app)
    body = other.get("/").get_data(as_text=True)
    assert "Northwind Handbook" in body
    assert "Lingoforge Web App" not in body
    assert "Northwind Docs" in body


def test_every_project_read_path_is_scoped(app, admin_client):
    pid = project_id(app, "lingoforge-web")
    sid = string_id(app, "lingoforge-web", "action.save")
    other = other_tenant_client(app)

    for path in [
        f"/projects/{pid}",
        f"/projects/{pid}/strings",
        f"/projects/{pid}/strings/{sid}",
        f"/projects/{pid}/strings/new",
        f"/projects/{pid}/translate/de",
        f"/projects/{pid}/export/de",
        f"/projects/{pid}/export/de/json",
    ]:
        assert other.get(path).status_code == 404, path


def test_writes_are_scoped_too(app, admin_client):
    pid = project_id(app, "lingoforge-web")
    sid = string_id(app, "lingoforge-web", "confirm.delete")
    other = other_tenant_client(app)
    token = session_csrf(other)

    api = other.post(
        f"/api/translations/{sid}/de",
        json={"text": "hijacked", "state": "approved"},
        headers={"X-CSRF-Token": token},
    )
    assert api.status_code == 404

    form = other.post(
        f"/projects/{pid}/translate/de/save",
        data={"csrf_token": token, "string_id": sid, "text": "hijacked", "state": "approved"},
    )
    assert form.status_code == 404

    with app.app_context():
        from db import get_db

        row = get_db().execute(
            "SELECT text FROM translations WHERE string_id = ?", (sid,)
        ).fetchone()
    assert row is None or row["text"] != "hijacked"


def test_project_slugs_are_unique_per_workspace(app, admin_client):
    other = other_tenant_client(app)
    token = csrf_from(other.get("/projects/new"))
    response = other.post(
        "/projects/new",
        data={
            "csrf_token": token,
            "name": "Second workspace web app",
            "slug": "lingoforge-web",
            "description": "",
            "source_locale": "en",
            "target_locales": ["de"],
        },
    )
    assert response.status_code == 302
    assert other.get("/").get_data(as_text=True).count("Second workspace web app") >= 1


def test_activity_feed_is_org_scoped(app, admin_client):
    other = other_tenant_client(app)
    body = other.get("/").get_data(as_text=True)
    assert "handbook.updated → de" in body
    assert "lingoforge-web-de.po" not in body
