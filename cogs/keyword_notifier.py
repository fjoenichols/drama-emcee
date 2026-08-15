"""
Keyword Notifier Cog — watches chat for activity tags and pings the matching role.

Listens for @mythic / @mythicplus / @raid / @raider in messages posted to the
allowlisted channels and replies with a role ping for each group tagged.

Detection and message formatting live in tasks/keyword_notifier.py; this Cog only
handles the Discord surface.
"""

import discord
from discord.ext import commands

from configs import discord_conf
from tasks import keyword_notifier

# Optional config — a live discord_conf.py predating this feature stays valid.
ALLOWED_CHANNEL_IDS: set[int] = set(
    getattr(discord_conf, "NOTIFIER_CHANNEL_IDS", []) or []
)
ROLE_IDS: dict[str, int] = {
    keyword_notifier.GROUP_MYTHIC_PLUS: getattr(discord_conf, "MYTHICPLUS_ROLE_ID", 0),
    keyword_notifier.GROUP_RAIDER: getattr(discord_conf, "RAIDER_ROLE_ID", 0),
}


class KeywordNotifierCog(commands.Cog, name="Keyword Notifier"):
    """Replies with a role ping when an activity keyword tag is posted."""

    def __init__(self, bot: commands.Bot) -> None:
        """Store a reference to the bot instance."""
        self.bot = bot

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

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Post a notification when a watched message tags an activity group."""
        if not self._is_watched(message):
            return

        groups = keyword_notifier.detect_groups(message.content)
        if not groups:
            return

        notification = keyword_notifier.build_notification(
            groups,
            mentions=self._mentions_for(groups),
            author=message.author.display_name,
            original_message=message.content,
        )

        # Only the roles we chose may ping — never @everyone, never the quoted
        # message's own user mentions.
        allowed = discord.AllowedMentions(
            everyone=False,
            users=False,
            roles=[
                discord.Object(id=ROLE_IDS[group])
                for group in groups
                if ROLE_IDS.get(group)
            ],
        )

        try:
            await message.reply(notification, allowed_mentions=allowed)
        except discord.HTTPException as e:
            print(f"Failed to post keyword notification: {e}")


async def setup(bot: commands.Bot) -> None:
    """Register the KeywordNotifierCog with the bot."""
    if not ALLOWED_CHANNEL_IDS:
        print(
            "  keyword_notifier: no NOTIFIER_CHANNEL_IDS configured — "
            "listener will ignore all messages"
        )
    await bot.add_cog(KeywordNotifierCog(bot))
