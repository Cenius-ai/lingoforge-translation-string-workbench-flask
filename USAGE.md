# Using Lingoforge

A walkthrough of the running app. Start it with `sh run.sh` and sign in as
`cenius@cenius.ai` / `cenius`.

## 1. The dashboard (`/`)

The landing screen is the workspace overview:

- four counters — projects, target languages, coverage % and approved cells — computed
  from one SQL aggregate;
- **Language progress**: one row per project language with a progress meter, approved
  count, needs-review count and open count, each linking straight into the workbench;
- **Recent activity**: who changed or exported what, with humanised timestamps;
- **Projects**: every catalogue with coverage and quick actions.

You land here after signing in, and it is the screen the command palette calls
"workbench".

## 2. Command palette (⌘K / Ctrl-K)

Press <kbd>⌘</kbd><kbd>K</kbd> (or <kbd>Ctrl</kbd><kbd>K</kbd>) anywhere. The palette
lists the dashboard, projects, the create form and — for every project — its detail
page, string list, each language workbench and each export. Type to filter, arrow keys
to move, Enter to open, Escape to close. The list is server-rendered, so it follows the
same tenant scoping as the rest of the app.

## 3. Create a project

`new-project` in the nav, or ⌘K → "New project".

- **Name** (2–80 characters) and an optional **slug** (derived from the name when
  blank; lowercase letters, digits and single dashes).
- **Source language** — the language the strings are authored in (`en` by default).
- **Target languages** — one to six checkboxes; the source language cannot also be a
  target.

Submitting creates the project plus one `locales` row per language, writes an activity
entry, and drops you on the project page. Errors appear under the field that caused
them, with everything you typed preserved. Duplicate slugs inside the same workspace are
rejected.

## 4. Add source strings

From the project page: **Add source string**.

- **Message id** — unique within the project, for example `action.save`. Start with a
  letter or digit; letters, digits, dots, dashes and underscores only.
- **Source text** — what translators work from; keep placeholders like `{done}` intact.
- **Context** — where it appears (`Top navigation`, `Toast`); exported as `msgctxt`.
- **Developer note** — exported as a `#.` comment.

After saving you land on the string detail page, which shows the source metadata and a
small editor for every target language.

## 5. The workbench (`/projects/<id>/translate/<code>`)

This is the product's main surface. One row per source string:

- left: message id, source text, context and developer note;
- right: a translation box, the current state chip and three actions.

| Action | Result |
| --- | --- |
| `Save` | stores the text as **translated** |
| `Needs review` | stores the text as **fuzzy** (marked `#, fuzzy` on export) |
| `Approve` | stores the text as **approved** — reviewers only |

Saves are sent as JSON with the CSRF token in `X-CSRF-Token`; the row updates its chip
and the language progress meter without a page reload. A status line under the meter
announces each save. While a save is in flight the row's buttons are disabled, so a
double click cannot write twice. If the server refuses (for example a translator trying
to approve), the message appears under the row and nothing is written.

Keyboard: <kbd>⌘</kbd>/<kbd>Ctrl</kbd> + <kbd>Enter</kbd> saves,
<kbd>⌘</kbd>/<kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>Enter</kbd> approves.

Deleting all text in a box and saving returns the string to **untranslated** — states
never drift away from the text they describe.

The filter bar switches between all / untranslated / translated / needs review /
approved, with counts. The language bar jumps between languages of the same project.

## 6. Export catalogues

From the project page, the workbench header, or the palette:

- **`.po`** — gettext catalogue for that language: header block, entries sorted by
  message id, `msgctxt` from context, `#.` developer notes, `#, fuzzy` on its own line
  for needs-review strings, untranslated entries with an empty `msgstr`, and proper
  escaping of `\`, `"`, newlines and tabs.
- **`.json`** — the same catalogue as data: `format`, `project`, `locale`, `stats`
  (total/translated/approved/fuzzy/percent) and `messages` keyed by message id with
  `text`, `state`, `source` and `context`.

Both downloads are recorded in the activity feed and are scoped to the signed-in
workspace.

## 7. Workspaces and roles

Two workspaces are seeded:

- **Lingoforge Labs** — `cenius` (admin), `maya` (manager), `sam` (translator);
- **Northwind Docs** — `ines` (admin).

Sign in as `sam@lingoforge.dev` / `translator` to see that the Approve button is
disabled and the server refuses approvals with "Only reviewers (manager or admin) can
approve translations."

Sign in as `ines@northwind.example` / `northwind` to see the second workspace: it has
its own project and activity, and the Lingoforge Labs URLs return 404 rather than
leaking data.

## 8. Empty and error states

- A workspace with no projects shows a one-line explanation plus the create button.
- A search with no hits says so and offers **Clear filter**.
- Unknown or foreign ids render the in-shell 404 page with a link back to the
  workbench.
- A project with no target languages, or no strings, explains what to do next instead of
  rendering an empty table.
