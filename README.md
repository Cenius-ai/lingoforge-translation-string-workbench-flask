# Lingoforge Translation String Workbench — Flask monitoring dashboard reference implementation

Want to run your own monitoring dashboard without paying for SaaS? **Lingoforge Translation String Workbench** is a free, Apache-2.0-licensed Flask project that you can clone and self-host today. **Lingoforge Translation String Workbench** is a self-hosted localization workspace for small product teams. Every Lingoforge Translation String Workbench feature — every screen, every seed record — is here. [Open Lingoforge Translation String Workbench on cenius.ai](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask) to modify it without writing code.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Flask-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![Lingoforge Translation String Workbench — monitoring dashboard](.github/media/poster.png)

![Lingoforge Translation String Workbench demo — monitoring dashboard built with Flask](.github/media/hero_flagship.gif)

▶ **[Video walkthrough](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask)** — see the app in action on the cenius.ai project page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="Lingoforge Translation String Workbench monitoring dashboard screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="Lingoforge Translation String Workbench monitoring dashboard screenshot 2"/> <img src=".github/media/shot-3.png" width="32%" alt="Lingoforge Translation String Workbench monitoring dashboard screenshot 3"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

No external services required: the entire monitoring dashboard runs from this Flask repo (61 files). Top-level layout: `instance/`, `lingoforge/`, `static/`, `templates/`, `tests/`. Run `./install.sh` once to install packages and populate demo data — the app is ready to use immediately after. Step-by-step setup guide: [`INSTALL.md`](INSTALL.md).

## Usage guide

A walkthrough of the running app. Start it with `sh run.sh` and sign in as
`cenius@cenius.ai` / `cenius`.

### 1. The dashboard (`/`)

The landing screen is the workspace overview:

- four counters — projects, target languages, coverage % and approved cells — computed
  from one SQL aggregate;
- **Language progress**: one row per project language with a progress meter, approved
  count, needs-review count and open count, each linking straight into the workbench;
- **Recent activity**: who changed or exported what, with humanised timestamps;
- **Projects**: every catalogue with coverage and quick actions.

You land here after signing in, and it is the screen the command palette calls
"workbench".

### 2. Command palette (⌘K / Ctrl-K)

Press <kbd>⌘</kbd><kbd>K</kbd> (or <kbd>Ctrl</kbd><kbd>K</kbd>) anywhere. The palette
lists the dashboard, projects, the create form and — for every project — its detail
page, string list, each language workbench and each export. Type to filter, arrow keys
to move, Enter to open, Escape to close. The list is server-rendered, so it follows the
same tenant scoping as the rest of the app.

### 3. Create a project

`new-project` in the nav, or ⌘K → "New project".

- **Name** (2–80 characters) and an optional **slug** (derived from the name when
  blank; lowercase letters, digits and single dashes).
- **Source language** — the language the strings are authored in (`en` by default).
- **Target languages** — one to six checkboxes; the source language cannot also be a
  target.

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I self-host Lingoforge Translation String Workbench?

`git clone` + `./install.sh` gets you a running instance — the install script provisions dependencies and demo data. Full steps live in [`INSTALL.md`](INSTALL.md); nothing external is needed to try it.

### Is white-labeling Lingoforge Translation String Workbench allowed?

Yes. You can edit the source directly under the MIT license, or [remix it on cenius.ai](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask) — the platform route grants full rebrand and relicense rights over your derivative.

### Can non-developers customise Lingoforge Translation String Workbench?

Non-developers can use [cenius.ai](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask) to make changes. Describe your goal in everyday language and the platform delivers an updated, ready-to-run project — zero coding on your part.

### Which technology stack does Lingoforge Translation String Workbench use?

Lingoforge Translation String Workbench runs on Flask. This repo holds the full production source: you can inspect every part of it before deploying.

### Can I build a business on Lingoforge Translation String Workbench?

The code is under the Apache-2.0 license, which allows commercial use without restriction. You can build, sell, and deploy it freely. Full text: [LICENSE](LICENSE).

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix Lingoforge Translation String Workbench on the marketplace](https://cenius.ai/marketplace/p/lingoforge-translation-string-workbench?ref=gh&utm_campaign=lingoforge-translation-string-workbench-flask) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
