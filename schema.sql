-- Lingoforge schema: orgs own projects, projects own locales + source strings,
-- every (string, locale) pair carries at most one translation with a state.

CREATE TABLE IF NOT EXISTS orgs (
    id          INTEGER PRIMARY KEY,
    name        TEXT    NOT NULL,
    slug        TEXT    NOT NULL UNIQUE,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    org_id        INTEGER NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    email         TEXT    NOT NULL UNIQUE,
    username      TEXT    NOT NULL UNIQUE,
    display_name  TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('admin', 'manager', 'translator')),
    created_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_users_org ON users(org_id);

CREATE TABLE IF NOT EXISTS projects (
    id            INTEGER PRIMARY KEY,
    org_id        INTEGER NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL,
    slug          TEXT    NOT NULL,
    description   TEXT    NOT NULL DEFAULT '',
    source_locale TEXT    NOT NULL DEFAULT 'en',
    created_by    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE (org_id, slug)
);
CREATE INDEX IF NOT EXISTS ix_projects_org ON projects(org_id);

CREATE TABLE IF NOT EXISTS locales (
    id         INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code       TEXT    NOT NULL,
    name       TEXT    NOT NULL,
    is_source  INTEGER NOT NULL DEFAULT 0 CHECK (is_source IN (0, 1)),
    UNIQUE (project_id, code)
);
CREATE INDEX IF NOT EXISTS ix_locales_project ON locales(project_id);

CREATE TABLE IF NOT EXISTS source_strings (
    id                INTEGER PRIMARY KEY,
    project_id        INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    msgid             TEXT    NOT NULL,
    source_text       TEXT    NOT NULL,
    context           TEXT    NOT NULL DEFAULT '',
    developer_comment TEXT    NOT NULL DEFAULT '',
    created_at        TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE (project_id, msgid)
);
CREATE INDEX IF NOT EXISTS ix_strings_project ON source_strings(project_id);

CREATE TABLE IF NOT EXISTS translations (
    id         INTEGER PRIMARY KEY,
    string_id  INTEGER NOT NULL REFERENCES source_strings(id) ON DELETE CASCADE,
    locale_id  INTEGER NOT NULL REFERENCES locales(id) ON DELETE CASCADE,
    text       TEXT    NOT NULL DEFAULT '',
    state      TEXT    NOT NULL DEFAULT 'untranslated'
               CHECK (state IN ('untranslated', 'translated', 'fuzzy', 'approved')),
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE (string_id, locale_id)
);
CREATE INDEX IF NOT EXISTS ix_translations_locale ON translations(locale_id, state);

CREATE TABLE IF NOT EXISTS activity (
    id         INTEGER PRIMARY KEY,
    org_id     INTEGER NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     TEXT    NOT NULL,
    detail     TEXT    NOT NULL DEFAULT '',
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS ix_activity_org ON activity(org_id, created_at DESC);

-- Login throttling windows (per identity and per client address).
CREATE TABLE IF NOT EXISTS login_attempts (
    id           INTEGER PRIMARY KEY,
    key          TEXT    NOT NULL,
    window_start INTEGER NOT NULL,
    count        INTEGER NOT NULL DEFAULT 0,
    UNIQUE (key, window_start)
);
