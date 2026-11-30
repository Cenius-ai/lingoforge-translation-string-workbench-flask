"""Catalogue exports: gettext .po correctness, JSON catalogue, scoping."""

from __future__ import annotations

import json

from conftest import project_id, string_id


def test_po_export_has_a_complete_header(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    response = admin_client.get(f"/projects/{pid}/export/de")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "attachment" in response.headers["Content-Disposition"]
    assert "lingoforge-web-de.po" in response.headers["Content-Disposition"]
    for header_line in [
        'msgid ""',
        'msgstr ""',
        '"MIME-Version: 1.0\\n"',
        '"Content-Type: text/plain; charset=UTF-8\\n"',
        '"Content-Transfer-Encoding: 8bit\\n"',
        '"Language: de\\n"',
        '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"',
    ]:
        assert header_line in body, header_line


def test_po_export_contains_translated_entries(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    body = admin_client.get(f"/projects/{pid}/export/de").get_data(as_text=True)
    assert 'msgid "action.save"' in body
    assert 'msgstr "Übersetzung speichern"' in body
    assert 'msgctxt "Workbench buttons"' in body
    assert "#. Keep it short: sits next to Approve." in body


def test_fuzzy_state_is_flagged_on_its_own_line(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    lines = admin_client.get(f"/projects/{pid}/export/de").get_data(as_text=True).splitlines()
    index = lines.index('msgid "state.fuzzy"')
    block = lines[max(index - 4, 0) : index]
    assert "#, fuzzy" in block
    # gettext wants the flag on its own line, before msgctxt/msgid.
    assert block.index("#, fuzzy") < block.index('msgctxt "String list filters"')
    assert 'msgstr "Prüfung nötig"' in lines[index + 1]


def test_po_export_is_sorted_by_message_id(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    body = admin_client.get(f"/projects/{pid}/export/de").get_data(as_text=True)
    msgids = [line[len('msgid "') : -1] for line in body.splitlines() if line.startswith('msgid "') and line != 'msgid ""']
    assert msgids == sorted(msgids)


def test_po_export_escapes_quotes_newlines_and_tabs(app, admin_client):
    pid = project_id(app, "lingoforge-web")
    tricky = 'He said "hi"\nand\tleft'
    with app.app_context():
        from db import get_db

        db = get_db()
        db.execute(
            "INSERT INTO source_strings (project_id, msgid, source_text) VALUES (?, ?, ?)",
            (pid, "zz.escaping", tricky),
        )
        sid = db.execute(
            "SELECT id FROM source_strings WHERE project_id = ? AND msgid = ?", (pid, "zz.escaping")
        ).fetchone()["id"]
        lid = db.execute(
            "SELECT id FROM locales WHERE project_id = ? AND code = 'de'", (pid,)
        ).fetchone()["id"]
        db.execute(
            "INSERT INTO translations (string_id, locale_id, text, state) VALUES (?, ?, ?, 'translated')",
            (sid, lid, 'Er sagte "hallo"\nund\tging'),
        )
        db.commit()

    body = admin_client.get(f"/projects/{pid}/export/de").get_data(as_text=True)
    assert 'msgstr "Er sagte \\"hallo\\"\\nund\\tging"' in body
    msgstr_line = [line for line in body.splitlines() if line.startswith('msgstr "Er sagte')][0]
    assert "\n" not in msgstr_line
    assert msgstr_line.endswith('"')


def test_json_catalogue_matches_the_database(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    response = admin_client.get(f"/projects/{pid}/export/de/json")
    assert response.status_code == 200
    assert response.mimetype == "application/json"
    catalogue = json.loads(response.get_data(as_text=True))

    assert catalogue["format"] == "lingoforge.catalogue/1"
    assert catalogue["locale"]["code"] == "de"
    assert catalogue["project"]["slug"] == "lingoforge-web"
    assert catalogue["messages"]["action.save"]["state"] == "approved"
    assert catalogue["messages"]["action.save"]["text"] == "Übersetzung speichern"
    assert catalogue["messages"]["state.fuzzy"]["state"] == "fuzzy"
    assert len(catalogue["messages"]) == catalogue["stats"]["total"] == 16
    assert catalogue["stats"]["percent"] == round(
        catalogue["stats"]["translated"] * 100 / catalogue["stats"]["total"]
    )


def test_untranslated_strings_export_with_an_empty_msgstr(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    body = admin_client.get(f"/projects/{pid}/export/de").get_data(as_text=True)
    lines = body.splitlines()
    index = lines.index('msgid "confirm.delete"')
    assert lines[index + 1] == 'msgstr ""'


def test_export_rejects_unknown_and_source_locales(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    assert admin_client.get(f"/projects/{pid}/export/xx").status_code == 404
    assert admin_client.get(f"/projects/{pid}/export/en").status_code == 404
    assert admin_client.get(f"/projects/{pid}/export/xx/json").status_code == 404


def test_export_is_tenant_scoped(admin_client, app):
    """Another workspace cannot pull this catalogue even with a valid id."""
    pid = project_id(app, "lingoforge-web")
    other = admin_client.application.test_client()
    from conftest import login

    login(other, identity="ines@northwind.example", password="northwind")
    assert other.get(f"/projects/{pid}/export/de").status_code == 404
    # ...while her own catalogue still exports.
    hers = project_id(app, "northwind-handbook")
    assert other.get(f"/projects/{hers}/export/de").status_code == 200
    assert other.get(f"/projects/{pid}/export/de/json").status_code == 404


def test_export_records_activity(admin_client, app):
    pid = project_id(app, "lingoforge-web")
    admin_client.get(f"/projects/{pid}/export/de")
    with app.app_context():
        from db import get_db

        row = get_db().execute(
            "SELECT detail FROM activity WHERE action = 'exported' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    assert row["detail"] == "lingoforge-web-de.po"


def test_exported_strings_keep_their_state_after_a_save(app, admin_client):
    from conftest import session_csrf

    sid = string_id(app, "lingoforge-web", "confirm.delete")
    pid = project_id(app, "lingoforge-web")
    admin_client.post(
        f"/api/translations/{sid}/de",
        json={"text": "Wirklich löschen?", "state": "approved"},
        headers={"X-CSRF-Token": session_csrf(admin_client)},
    )
    body = admin_client.get(f"/projects/{pid}/export/de").get_data(as_text=True)
    lines = body.splitlines()
    index = lines.index('msgid "confirm.delete"')
    assert lines[index + 1] == 'msgstr "Wirklich löschen?"'
