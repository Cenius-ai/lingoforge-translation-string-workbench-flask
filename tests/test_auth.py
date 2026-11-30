"""Authentication: the seeded demo login, rejection paths, redirects, CSRF and limits."""

from __future__ import annotations

from werkzeug.security import check_password_hash

from conftest import DEMO_EMAIL, csrf_from, login


def test_login_page_shows_the_demo_hint(client):
    page = client.get("/login")
    body = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "Demo: cenius@cenius.ai / cenius" in body
    # The auth contract points at these selectors, so they must exist verbatim.
    assert 'name="email"' in body
    assert 'name="password"' in body
    assert 'id="login-form"' in body


def test_anonymous_visitor_is_sent_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_demo_login_lands_on_a_data_rendering_dashboard(client):
    response = login(client)
    assert response.status_code == 302
    assert response.headers["Location"] == "/"

    page = client.get("/")
    body = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "Workbench" in body
    assert "Lingoforge Web App" in body


def test_login_accepts_username_and_uppercase_email(make_app):
    by_username = make_app().test_client()
    assert login(by_username, identity="cenius").status_code == 302

    by_email = make_app().test_client()
    assert login(by_email, identity="CENIUS@CENIUS.AI").status_code == 302


def test_wrong_password_is_rejected_with_one_generic_error(make_app):
    client = make_app().test_client()
    response = login(client, password="not-the-password")
    assert response.status_code == 401
    body = response.get_data(as_text=True)
    assert "That email or password is not correct." in body
    # The failure must not reveal which half was wrong.
    assert "unknown account" not in body.lower()
    assert client.get("/").status_code == 302


def test_unknown_identity_is_rejected(make_app):
    client = make_app().test_client()
    assert login(client, identity="nobody@example.com").status_code == 401


def test_quick_demo_sign_in_works(client):
    token = csrf_from(client.get("/login"))
    response = client.post("/login/demo", data={"csrf_token": token})
    assert response.status_code == 302
    assert client.get("/").status_code == 200


def test_login_post_requires_csrf_token(client):
    response = client.post("/login", data={"email": DEMO_EMAIL, "password": "cenius"})
    assert response.status_code == 400


def test_open_redirect_is_blocked_but_safe_next_is_kept(make_app):
    hostile = make_app().test_client()
    response = login(hostile, next_url="//evil.example/steal")
    assert response.status_code == 302
    assert response.headers["Location"] == "/"

    absolute = make_app().test_client()
    assert login(absolute, next_url="https://evil.example").headers["Location"] == "/"

    friendly = make_app().test_client()
    response = login(friendly, next_url="/projects")
    assert response.headers["Location"] == "/projects"
    assert friendly.get("/projects").status_code == 200


def test_logout_requires_post_and_clears_the_session(admin_client):
    assert admin_client.get("/logout").status_code == 405
    token = csrf_from(admin_client.get("/"))
    response = admin_client.post("/logout", data={"csrf_token": token})
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    assert admin_client.get("/").status_code == 302


def test_login_is_rate_limited(make_app):
    client = make_app(LOGIN_MAX_ATTEMPTS=2).test_client()
    assert login(client, password="wrong-1").status_code == 401
    assert login(client, password="wrong-2").status_code == 401
    assert login(client, password="wrong-3").status_code == 429


def test_seeded_demo_password_is_hashed_not_plaintext(app):
    with app.app_context():
        from db import get_db

        row = get_db().execute("SELECT * FROM users WHERE email = ?", (DEMO_EMAIL,)).fetchone()
    assert row is not None
    assert row["password_hash"] != "cenius"
    assert "cenius" not in row["password_hash"]
    assert check_password_hash(row["password_hash"], "cenius")


def test_seed_is_idempotent(app):
    from lingoforge.seed_data import seed_database

    with app.app_context():
        from db import get_db

        before = get_db().execute("SELECT COUNT(*) AS n FROM translations").fetchone()["n"]

    seed_database(app.config["TEST_DB_PATH"])
    seed_database(app.config["TEST_DB_PATH"])

    with app.app_context():
        from db import get_db

        after = get_db().execute("SELECT COUNT(*) AS n FROM translations").fetchone()["n"]
        users = get_db().execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]

    assert after == before
    assert users == 4

def test_expired_session_says_so_and_keeps_the_target(make_app):
    client = make_app().test_client()
    response = client.get("/projects")
    assert response.status_code == 302
    location = response.headers["Location"]
    assert "next=" in location and "expired=1" in location

    page = client.get(location)
    body = page.get_data(as_text=True)
    assert "Your session expired" in body

    token = csrf_from(page)
    signed_in = client.post(
        "/login",
        data={"csrf_token": token, "email": DEMO_EMAIL, "password": "cenius", "next": "/projects"},
    )
    assert signed_in.headers["Location"] == "/projects"
    assert client.get("/projects").status_code == 200
