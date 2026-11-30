"""Screen rendering: every page renders seeded content, assets resolve, headers set."""

from __future__ import annotations

from conftest import project_id, string_id


def test_dashboard_renders_kpis_projects_and_activity(admin_client):
    body = admin_client.get("/").get_data(as_text=True)
    assert "Language progress" in body
    assert "Recent activity" in body
    assert "Lingoforge Web App" in body
    assert "Docs Portal" in body
    assert "Mobile Client" in body
    # Seeded activity for this org, humanised timestamp included.
    assert "action.save → de" in body
    assert "just now" in body or "min ago" in body or "h ago" in body


def test_project_index_renders_and_filters(admin_client):
    body = admin_client.get("/projects").get_data(as_text=True)
    assert "Lingoforge Web App" in body
    filtered = admin_client.get("/projects?q=mobile").get_data(as_text=True)
    table = filtered.split("<table", 1)[1].split("</table>", 1)[0]
    assert "Mobile Client" in table
    assert "Docs Portal" not in table


def test_project_detail_renders_locales_and_strings(app, admin_client):
    pid = project_id(app, "lingoforge-web")
    page = admin_client.get(f"/projects/{pid}")
    body = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "Languages" in body
    assert "German" in body and "French" in body and "Japanese" in body
    assert "action.save" in body
    assert f"/projects/{pid}/export/de" in body


def test_string_list_and_detail_render(app, admin_client):
    pid = project_id(app, "lingoforge-web")
    sid = string_id(app, "lingoforge-web", "action.save")

    listed = admin_client.get(f"/projects/{pid}/strings").get_data(as_text=True)
    assert "action.save" in listed
    assert "Save translation" in listed

    detail = admin_client.get(f"/projects/{pid}/strings/{sid}").get_data(as_text=True)
    assert "Save translation" in detail
    assert "Übersetzung speichern" in detail
    assert "Translations" in detail


def test_workbench_renders_editor_rows(app, admin_client):
    pid = project_id(app, "lingoforge-web")
    page = admin_client.get(f"/projects/{pid}/translate/de")
    body = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "Workbench · German" in body
    assert 'data-endpoint="/api/translations/' in body
    assert "Übersetzung speichern" in body
    assert 'id="wb-meter"' in body


def test_workbench_state_filter(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    body = admin_client.get(f"/projects/{pid}/translate/de?state=fuzzy").get_data(as_text=True)
    assert "state.fuzzy" in body
    assert "action.save" not in body


def test_unknown_pages_are_in_app_shell_404s(admin_client):
    page = admin_client.get("/projects/999999")
    body = page.get_data(as_text=True)
    assert page.status_code == 404
    assert "Not found" in body
    assert "Back to the workbench" in body


def test_health_endpoint(admin_client):
    response = admin_client.get("/health")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "ok"


def test_static_assets_are_served(client):
    for path, mimetype in [
        ("/static/css/app.css", "text/css"),
        ("/static/js/app.js", "javascript"),
        ("/static/js/auth.js", "javascript"),
        ("/static/js/workbench.js", "javascript"),
        ("/static/fonts/IBMPlexMono-400-latin.woff2", "font"),
        ("/static/favicon.svg", "svg"),
    ]:
        response = client.get(path)
        assert response.status_code == 200, path
        assert mimetype in response.mimetype, (path, response.mimetype)


def test_security_headers_on_html(client):
    response = client.get("/login")
    csp = response.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_pages_do_not_contain_inline_scripts_or_handlers(admin_client):
    body = admin_client.get("/").get_data(as_text=True)
    assert "<script>" not in body
    assert "onclick=" not in body
    assert "<script src=\"/static/js/app.js\"" in body

def test_product_name_is_visible_on_every_screen(app, client):
    from conftest import login, project_id

    name = "Lingoforge Translation String Workbench"
    assert name in client.get("/login").get_data(as_text=True)

    login(client)
    pid = project_id(app, "lingoforge-web")
    for path in [
        "/",
        "/projects",
        "/projects/new",
        f"/projects/{pid}",
        f"/projects/{pid}/strings",
        f"/projects/{pid}/translate/de",
    ]:
        assert name in client.get(path).get_data(as_text=True), path
