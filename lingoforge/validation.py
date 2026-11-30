"""Input validation for the two writable forms (project and source string).

Hand-rolled on purpose: the product needs a handful of strict shapes, not a schema
library. Every validator returns cleaned data plus per-field error messages that the
templates render next to the offending field.
"""

from __future__ import annotations

import re

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MSGID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,119}$")
LOCALE_CODE_RE = re.compile(r"^[a-z]{2,3}(?:[-_][A-Za-z0-9]{2,4})?$")

# Languages the picker offers (code -> English name used in .po headers).
LOCALE_NAMES: dict[str, str] = {
    "en": "English",
    "de": "German",
    "es": "Spanish",
    "fr": "French",
    "it": "Italian",
    "ja": "Japanese",
    "nl": "Dutch",
    "pl": "Polish",
    "pt_BR": "Portuguese (Brazil)",
    "sv": "Swedish",
    "uk": "Ukrainian",
    "zh_Hans": "Chinese (Simplified)",
}

MAX_TARGET_LOCALES = 6


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:60].strip("-")


def validate_project_form(form) -> tuple[dict, dict]:
    errors: dict[str, str] = {}

    name = (form.get("name") or "").strip()
    if len(name) < 2:
        errors["name"] = "Give the project a name of at least 2 characters."
    elif len(name) > 80:
        errors["name"] = "Keep the project name under 80 characters."

    slug_input = (form.get("slug") or "").strip().lower()
    slug = slug_input or slugify(name)
    if not slug:
        errors["slug"] = "A slug is required (for example: mobile-client)."
    elif not SLUG_RE.match(slug):
        errors["slug"] = "Use lowercase letters, digits and single dashes only."
    elif len(slug) > 60:
        errors["slug"] = "Keep the slug under 60 characters."

    description = (form.get("description") or "").strip()
    if len(description) > 400:
        errors["description"] = "Keep the description under 400 characters."

    source_locale = (form.get("source_locale") or "en").strip()
    if source_locale not in LOCALE_NAMES:
        errors["source_locale"] = "Pick a source language from the list."

    targets = [code for code in form.getlist("target_locales") if code in LOCALE_NAMES]
    deduped: list[str] = []
    for code in targets:
        if code not in deduped:
            deduped.append(code)
    if not deduped:
        errors["target_locales"] = "Pick at least one target language."
    elif len(deduped) > MAX_TARGET_LOCALES:
        errors["target_locales"] = f"Pick at most {MAX_TARGET_LOCALES} target languages."
    elif source_locale in deduped:
        errors["target_locales"] = "The source language cannot also be a target language."

    data = {
        "name": name,
        "slug": slug,
        "description": description,
        "source_locale": source_locale,
        "target_locales": deduped,
    }
    return data, errors


def validate_string_form(form) -> tuple[dict, dict]:
    errors: dict[str, str] = {}

    msgid = (form.get("msgid") or "").strip()
    if not msgid:
        errors["msgid"] = "Every string needs a message id (for example: action.save)."
    elif not MSGID_RE.match(msgid):
        errors["msgid"] = (
            "Message ids start with a letter or digit and may contain letters, digits, "
            "dots, dashes and underscores (max 120 characters)."
        )

    source_text = (form.get("source_text") or "").strip()
    if not source_text:
        errors["source_text"] = "Add the source text translators will work from."
    elif len(source_text) > 2000:
        errors["source_text"] = "Keep the source text under 2000 characters."

    context = (form.get("context") or "").strip()
    if len(context) > 200:
        errors["context"] = "Keep the context note under 200 characters."

    developer_comment = (form.get("developer_comment") or "").strip()
    if len(developer_comment) > 500:
        errors["developer_comment"] = "Keep the developer note under 500 characters."

    data = {
        "msgid": msgid,
        "source_text": source_text,
        "context": context,
        "developer_comment": developer_comment,
    }
    return data, errors
