"""
Keyword Notifier Cog — watches chat for activity tags and pings the matching role.

Listens for @mythic / @mythicplus / @raid / @raider in messages posted to the
allowlisted channels and posts a role ping for each group tagged. Each group can
broadcast to its own list of destination channels; a group with no destinations
configured is answered in the channel the tag came from.

Commands:
  /ping_role <role> <message> [channel] — post a test notification (Manage Server only)

Detection, formatting, and routing live in tasks/keyword_notifier.py; this Cog only
handles the Discord surface.
"""

import discord
from discord import Interaction, app_commands
from discord.ext import commands

from configs import discord_conf
from tasks import keyword_notifier

MYTHIC_PLUS = keyword_notifier.GROUP_MYTHIC_PLUS
RAIDER = keyword_notifier.GROUP_RAIDER

# Optional config — a live discord_conf.py predating this feature stays valid.
ALLOWED_CHANNEL_IDS: set[int] = set(
    getattr(discord_conf, "NOTIFIER_CHANNEL_IDS", []) or []
)
ROLE_IDS: dict[str, int] = {
    MYTHIC_PLUS: getattr(discord_conf, "MYTHICPLUS_ROLE_ID", 0),
    RAIDER: getattr(discord_conf, "RAIDER_ROLE_ID", 0),
}
# Where each group broadcasts. Empty list -> answer in the triggering channel.
DESTINATION_CHANNEL_IDS: dict[str, list[int]] = {
    MYTHIC_PLUS: list(getattr(discord_conf, "MYTHICPLUS_CHANNEL_IDS", []) or []),
    RAIDER: list(getattr(discord_conf, "RAIDER_CHANNEL_IDS", []) or []),
}


class KeywordNotifierCog(commands.Cog, name="Keyword Notifier"):
    """Replies with a role ping when an activity keyword tag is posted."""

    def __init__(self, bot: commands.Bot) -> None:
        """Store a reference to the bot instance."""
        self.bot = bot

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    def _is_watched(self, message: discord.Message) -> bool:
        """Return True if the message should be scanned for activity tags."""
        if message.author.bot or message.guild is None:
            return False
        return message.channel.id in ALLOWED_CHANNEL_IDS

    def _mentions_for(self, groups: list[str]) -> dict[str, str]:
        """Map each group to its role mention, falling back to plain text."""
        return {
            group: f"<@&{ROLE_IDS[group]}>" if ROLE_IDS.get(group) else f"@{group}"
            for group in groups
        }

    @staticmethod
    def _allowed_mentions(role_ids: list[int]) -> discord.AllowedMentions:
        """Permit pinging only the given roles — never @everyone, never users."""
        return discord.AllowedMentions(
            everyone=False,
            users=False,
            roles=[discord.Object(id=role_id) for role_id in role_ids if role_id],
        )

    @staticmethod
    def _describe_error(error: discord.HTTPException) -> str:
        """Render a Discord API error with the details needed to diagnose it."""
        return f"HTTP {error.status} (error code {error.code}): {error.text}"

    # -----------------------------------------------------------------------
    # Listener
    # -----------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Post a notification when a watched message tags an activity group."""
        if not self._is_watched(message):
            return

        groups = keyword_notifier.detect_groups(message.content)
        if not groups:
            return

        routed = keyword_notifier.route_notifications(
            groups,
            destinations=DESTINATION_CHANNEL_IDS,
            fallback_channel_id=message.channel.id,
        )

        for channel_id, channel_groups in routed.items():
            await self._post_notification(message, channel_id, channel_groups)

    async def _post_notification(
        self, message: discord.Message, channel_id: int, groups: list[str]
    ) -> None:
        """Send one notification for the given groups to a single channel."""
        is_source_channel = channel_id == message.channel.id
        channel = message.channel if is_source_channel else self.bot.get_channel(channel_id)

        if channel is None:
            print(
                f"keyword_notifier: destination channel {channel_id} not found "
                f"(wrong id, or the bot cannot see it)"
            )
            return

        notification = keyword_notifier.build_notification(
            groups,
            mentions=self._mentions_for(groups),
            author=message.author.display_name,
            original_message=message.content,
            # Only link back when the ping lands somewhere other than the source.
            jump_url=None if is_source_channel else message.jump_url,
        )
        allowed = self._allowed_mentions([ROLE_IDS.get(group, 0) for group in groups])

        try:
            if is_source_channel:
                await message.reply(notification, allowed_mentions=allowed)
            else:
                await channel.send(notification, allowed_mentions=allowed)
        except discord.HTTPException as e:
            print(
                f"keyword_notifier: failed to post {groups} to #{channel} "
                f"({channel_id}) — {self._describe_error(e)}"
            )

    # -----------------------------------------------------------------------
    # Commands
    # -----------------------------------------------------------------------

    @app_commands.command(
        name="ping_role",
        description="Test posting a role notification to a channel",
    )
    @app_commands.describe(
        role="Role to ping",
        message="Message to quote in the notification",
        channel="Channel to post in (defaults to the current channel)",
    )
    @app_commands.default_permissions(manage_guild=True)
    async def ping_role(
        self,
        interaction: Interaction,
        role: discord.Role,
        message: str,
        channel: discord.TextChannel | None = None,
    ) -> None:
        """Post a notification via the same channel-send path the listener uses.

        Slash command replies travel on the interaction token, which ignores the
        bot's channel permissions — so this deliberately posts with channel.send()
        instead, then reports the outcome privately. That makes it reproduce the
        listener's failures rather than hiding them.
        """
        target = channel or interaction.channel

        notification = keyword_notifier.build_notification(
            [role.name],
            mentions={role.name: role.mention},
            author=interaction.user.display_name,
            original_message=message,
        )

        try:
            await target.send(
                notification, allowed_mentions=self._allowed_mentions([role.id])
            )
        except discord.HTTPException as e:
            await interaction.response.send_message(
                f"Failed to post to {target.mention} — {self._describe_error(e)}",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f"Posted a {role.mention} notification to {target.mention}.",
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )


async def setup(bot: commands.Bot) -> None:
    """Register the KeywordNotifierCog with the bot."""
    if not ALLOWED_CHANNEL_IDS:
        print(
            "  keyword_notifier: no NOTIFIER_CHANNEL_IDS configured — "
            "listener will ignore all messages"
        )
    else:
        print(
            f"  keyword_notifier: watching {sorted(ALLOWED_CHANNEL_IDS)}; "
            f"mythicplus -> {DESTINATION_CHANNEL_IDS[MYTHIC_PLUS] or 'source channel'}, "
            f"raider -> {DESTINATION_CHANNEL_IDS[RAIDER] or 'source channel'}"
        )
    await bot.add_cog(KeywordNotifierCog(bot))
