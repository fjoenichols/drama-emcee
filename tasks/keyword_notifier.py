"""
Keyword Notifier Task

Pure (Discord-free) logic for detecting activity keyword tags in a chat message
and building the notification text that should be posted in response.

Recognised tags (case-insensitive):
    @mythic, @mythicplus  -> the "mythicplus" group
    @raid,   @raider      -> the "raider" group

This module never imports discord — it takes a plain message string and returns
plain strings, so it can be unit tested in isolation. The Discord surface lives
in cogs/keyword_notifier.py.

Usage (CLI):
    python -m tasks.keyword_notifier "who's up for @mythic tonight?"
"""

import re
import sys

GROUP_MYTHIC_PLUS = "mythicplus"
GROUP_RAIDER = "raider"

# Canonical output order — a message tagging both groups lists them this way.
GROUP_ORDER = (GROUP_MYTHIC_PLUS, GROUP_RAIDER)

# Keyword (without the leading "@") -> notification group.
KEYWORD_GROUPS: dict[str, str] = {
    "mythic": GROUP_MYTHIC_PLUS,
    "mythicplus": GROUP_MYTHIC_PLUS,
    "raid": GROUP_RAIDER,
    "raider": GROUP_RAIDER,
}

# Longest keyword first so "@mythicplus" matches as one tag rather than "@mythic".
# (?<!\w) stops "foo@raid" matching; \b stops "@raiders" matching.
_TAG_PATTERN = re.compile(
    r"(?<!\w)@(" + "|".join(sorted(KEYWORD_GROUPS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

# Discord hard-caps messages at 2000 characters; keep the quoted original short.
MAX_QUOTED_LENGTH = 500


def detect_groups(content: str) -> list[str]:
    """Return the notification groups tagged in a message, in canonical order."""
    if not content:
        return []

    found = {KEYWORD_GROUPS[match.lower()] for match in _TAG_PATTERN.findall(content)}
    return [group for group in GROUP_ORDER if group in found]


def _quote(content: str) -> str:
    """Render message content as a Discord blockquote, truncated if overlong."""
    text = content.strip()
    if len(text) > MAX_QUOTED_LENGTH:
        text = text[:MAX_QUOTED_LENGTH].rstrip() + "…"
    return "\n".join(f"> {line}" for line in text.splitlines())


def build_notification(
    groups: list[str],
    mentions: dict[str, str] | None = None,
    author: str | None = None,
    original_message: str | None = None,
) -> str | None:
    """Build the notification text for the given groups, or None if there are none.

    mentions maps a group name to the text used to address it — a Discord role
    mention such as "<@&123>" in production, or a plain "@mythicplus" fallback.
    """
    if not groups:
        return None

    mentions = mentions or {}
    targets = " ".join(mentions.get(group, f"@{group}") for group in groups)

    line = f"Notification for {targets}"
    if author:
        line += f" — from {author}"

    if original_message and original_message.strip():
        return f"{line}\n{_quote(original_message)}"
    return line


def run(content: str) -> str | None:
    """Detect tags in content, print the resulting notification, and return it."""
    notification = build_notification(
        detect_groups(content), original_message=content
    )
    print(notification if notification else "(no activity tags found)")
    return notification


if __name__ == "__main__":
    run(" ".join(sys.argv[1:]))
