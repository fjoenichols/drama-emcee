"""
Tests for tasks/keyword_notifier.py

Run with:  pytest tests/
"""

from tasks import keyword_notifier as notifier

MYTHIC = notifier.GROUP_MYTHIC_PLUS
RAIDER = notifier.GROUP_RAIDER


# ---------------------------------------------------------------------------
# detect_groups
# ---------------------------------------------------------------------------

class TestDetectGroups:
    """Unit tests for keyword tag detection."""

    def test_detects_each_keyword(self) -> None:
        """Every recognised keyword maps to its notification group."""
        assert notifier.detect_groups("@mythic") == [MYTHIC]
        assert notifier.detect_groups("@mythicplus") == [MYTHIC]
        assert notifier.detect_groups("@raid") == [RAIDER]
        assert notifier.detect_groups("@raider") == [RAIDER]

    def test_matching_is_case_insensitive(self) -> None:
        """Tags match regardless of casing."""
        assert notifier.detect_groups("@MythicPlus and @RAID") == [MYTHIC, RAIDER]

    def test_returns_canonical_order_regardless_of_appearance(self) -> None:
        """Both groups are returned mythicplus-first even if raid was tagged first."""
        assert notifier.detect_groups("@raid then @mythic") == [MYTHIC, RAIDER]

    def test_deduplicates_repeated_tags(self) -> None:
        """Repeating a group's keywords still yields a single entry."""
        assert notifier.detect_groups("@mythic @mythicplus @mythic") == [MYTHIC]

    def test_ignores_tags_inside_longer_words(self) -> None:
        """Word-boundary matching rejects partial keyword hits."""
        assert notifier.detect_groups("@mythicplusfoo") == []
        assert notifier.detect_groups("@raiders") == []
        assert notifier.detect_groups("email@raid.com") == []

    def test_ignores_untagged_words(self) -> None:
        """Keywords without a leading @ are not tags."""
        assert notifier.detect_groups("doing mythic keys and a raid") == []

    def test_handles_empty_content(self) -> None:
        """Empty or whitespace-only content yields no groups."""
        assert notifier.detect_groups("") == []
        assert notifier.detect_groups("   ") == []


# ---------------------------------------------------------------------------
# build_notification
# ---------------------------------------------------------------------------

class TestBuildNotification:
    """Unit tests for notification message construction."""

    def test_returns_none_without_groups(self) -> None:
        """No tagged groups means no message to post."""
        assert notifier.build_notification([]) is None

    def test_falls_back_to_plain_text_without_mentions(self) -> None:
        """Unconfigured role IDs produce plain @group text."""
        assert notifier.build_notification([MYTHIC]) == "Notification for @mythicplus"

    def test_uses_role_mentions_when_provided(self) -> None:
        """Configured role mentions are substituted for the group names."""
        result = notifier.build_notification([RAIDER], mentions={RAIDER: "<@&42>"})

        assert result == "Notification for <@&42>"

    def test_combines_both_groups_in_one_message(self) -> None:
        """A message tagging both groups pings both in a single line."""
        result = notifier.build_notification(
            [MYTHIC, RAIDER], mentions={MYTHIC: "<@&1>", RAIDER: "<@&2>"}
        )

        assert result == "Notification for <@&1> <@&2>"

    def test_includes_author_and_quoted_original(self) -> None:
        """Author and original text are appended when supplied."""
        result = notifier.build_notification(
            [MYTHIC], author="Sean", original_message="keys at 8? @mythic"
        )

        assert result == "Notification for @mythicplus — from Sean\n> keys at 8? @mythic"

    def test_quotes_every_line_of_a_multiline_original(self) -> None:
        """Multi-line originals are fully blockquoted."""
        result = notifier.build_notification([MYTHIC], original_message="line one\nline two")

        assert result.endswith("> line one\n> line two")

    def test_truncates_an_overlong_original(self) -> None:
        """Long originals are cut to MAX_QUOTED_LENGTH with an ellipsis."""
        result = notifier.build_notification([MYTHIC], original_message="x" * 900)

        assert result.endswith("…")
        assert len(result) < 700

    def test_omits_quote_for_blank_original(self) -> None:
        """A whitespace-only original adds no blockquote."""
        result = notifier.build_notification([MYTHIC], original_message="   ")

        assert result == "Notification for @mythicplus"
