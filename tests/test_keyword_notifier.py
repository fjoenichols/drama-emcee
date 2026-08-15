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

    def test_appends_jump_url_last(self) -> None:
        """A jump link is added on its own line beneath the quote."""
        result = notifier.build_notification(
            [MYTHIC], original_message="keys?", jump_url="https://discord.com/x/y/z"
        )

        assert result.splitlines()[-1] == "https://discord.com/x/y/z"

    def test_omits_jump_url_when_absent(self) -> None:
        """No jump link means no trailing line."""
        result = notifier.build_notification([MYTHIC], original_message="keys?")

        assert "https://" not in result


# ---------------------------------------------------------------------------
# route_notifications
# ---------------------------------------------------------------------------

class TestRouteNotifications:
    """Unit tests for mapping groups onto destination channels."""

    def test_routes_each_group_to_its_own_channels(self) -> None:
        """Groups broadcast only to the channels configured for them."""
        routed = notifier.route_notifications(
            [MYTHIC, RAIDER], destinations={MYTHIC: [10], RAIDER: [20]}
        )

        assert routed == {10: [MYTHIC], 20: [RAIDER]}

    def test_combines_groups_sharing_a_channel(self) -> None:
        """A channel listed for both groups gets one message naming both."""
        routed = notifier.route_notifications(
            [MYTHIC, RAIDER], destinations={MYTHIC: [10, 30], RAIDER: [30]}
        )

        assert routed == {10: [MYTHIC], 30: [MYTHIC, RAIDER]}

    def test_fans_out_to_multiple_channels(self) -> None:
        """One group can broadcast to several channels."""
        routed = notifier.route_notifications([RAIDER], destinations={RAIDER: [1, 2, 3]})

        assert routed == {1: [RAIDER], 2: [RAIDER], 3: [RAIDER]}

    def test_falls_back_to_source_channel_per_group(self) -> None:
        """A group with no destinations is answered where the tag was posted."""
        routed = notifier.route_notifications(
            [MYTHIC, RAIDER], destinations={MYTHIC: [10]}, fallback_channel_id=99
        )

        assert routed == {10: [MYTHIC], 99: [RAIDER]}

    def test_falls_back_entirely_without_destinations(self) -> None:
        """With nothing configured, both groups reply in the source channel."""
        routed = notifier.route_notifications([MYTHIC, RAIDER], fallback_channel_id=99)

        assert routed == {99: [MYTHIC, RAIDER]}

    def test_drops_groups_with_no_destination_and_no_fallback(self) -> None:
        """Without a fallback, an unconfigured group is simply not posted."""
        routed = notifier.route_notifications([MYTHIC, RAIDER], destinations={MYTHIC: [10]})

        assert routed == {10: [MYTHIC]}

    def test_deduplicates_a_repeated_channel_id(self) -> None:
        """A channel listed twice for the same group still gets one entry."""
        routed = notifier.route_notifications([MYTHIC], destinations={MYTHIC: [10, 10]})

        assert routed == {10: [MYTHIC]}

    def test_returns_empty_without_groups(self) -> None:
        """No groups means nothing to route."""
        assert notifier.route_notifications([], fallback_channel_id=99) == {}
