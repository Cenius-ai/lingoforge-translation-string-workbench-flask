"""The translation state machine.

This module is the only place that decides which state a translation may move to;
routes and the JSON endpoint ask it for a verdict instead of writing ``state``
themselves. Approval is reserved for reviewers (manager/admin) and always needs
non-empty text.
"""

from __future__ import annotations

STATES = ("untranslated", "translated", "fuzzy", "approved")

STATE_LABELS = {
    "untranslated": "Untranslated",
    "translated": "Translated",
    "fuzzy": "Needs review",
    "approved": "Approved",
}

REVIEW_ROLES = {"manager", "admin"}

ALLOWED_TRANSITIONS: frozenset[tuple[str, str]] = frozenset(
    {
        ("untranslated", "translated"),
        ("untranslated", "fuzzy"),
        ("untranslated", "approved"),
        ("translated", "fuzzy"),
        ("translated", "approved"),
        ("translated", "untranslated"),
        ("fuzzy", "translated"),
        ("fuzzy", "approved"),
        ("fuzzy", "untranslated"),
        ("approved", "fuzzy"),
        ("approved", "translated"),
        ("approved", "untranslated"),
    }
)


class TransitionError(ValueError):
    """A requested state change is not legal for this text or this actor."""


def resolve_target(current_state: str, text: str, requested_state: str | None) -> str:
    """Clearing the text always means 'untranslated', whatever button was pressed."""
    if not text.strip():
        return "untranslated"
    return requested_state or "translated"


def validate(current_state: str, target_state: str, text: str, role: str) -> str:
    if target_state not in STATES:
        raise TransitionError("Unknown translation state.")
    if target_state == current_state or target_state == "untranslated":
        return target_state
    if (current_state, target_state) not in ALLOWED_TRANSITIONS:
        raise TransitionError(
            f"A {STATE_LABELS[current_state].lower()} string cannot move straight to "
            f"{STATE_LABELS[target_state].lower()}."
        )
    if not text.strip():
        raise TransitionError("Add a translation before changing its state.")
    if target_state == "approved" and role not in REVIEW_ROLES:
        raise TransitionError("Only reviewers (manager or admin) can approve translations.")
    return target_state
