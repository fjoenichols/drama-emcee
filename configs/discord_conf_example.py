"""
Example Discord bot config.
Copy this file to configs/discord_conf.py and fill in your credentials.
"""

TOKEN = "[ discord bot token ]"
WEBHOOK_URL = "[ discord webhook url ]"
LEADERBOARD_WEBHOOK_URL = "[ leaderboard discord webhook url ]"

# --- Keyword notifier (cogs/keyword_notifier.py) ---------------------------
# Channels the bot watches for @mythic / @mythicplus / @raid / @raider tags.
# Leave empty to disable the listener entirely.
NOTIFIER_CHANNEL_IDS: list[int] = []

# Roles pinged by the notifier. Leave as 0 to post plain text instead of a ping.
MYTHICPLUS_ROLE_ID = 0
RAIDER_ROLE_ID = 0

# Where each group's notification is posted. Leave a list empty to answer in the
# channel the tag was posted in (the original reply-in-place behaviour).
MYTHICPLUS_CHANNEL_IDS: list[int] = []
RAIDER_CHANNEL_IDS: list[int] = []
