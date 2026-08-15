# drama-emcee

A Discord bot for the World of Warcraft guild **Drama Club** on US Mug'thol.

Integrates with the [Battle.net API](https://develop.battle.net/) to query guild roster and crafting profession data, cached in Redis for fast Discord responses.

---

## Features

| Slash Command | Description |
|---|---|
| `/ping` | Show bot latency |
| `/roll d` | Roll a die with *d* sides |
| `/who_knows_recipe <recipe>` | List guild members who know a specific crafting recipe |
| `/ping_role <role> <message> [channel]` | Post a test role notification to a channel (Manage Server only) |

### Keyword Notifier

In allowlisted channels, posting `@mythic`, `@mythicplus`, `@raid`, or `@raider` makes the bot
post a ping for the matching role:

```
Notification for @mythicplus @raider — from Sean
> keys at 8 tonight @mythic and @raid pull at 9
```

Matching is case-insensitive and word-bounded (`@raiders` and `email@raid.com` do not trigger).

**Configuration** (`configs/discord_conf.py`):

| Setting | Purpose |
|---|---|
| `NOTIFIER_CHANNEL_IDS` | Channels the bot listens in. Empty = feature disabled. |
| `MYTHICPLUS_ROLE_ID` / `RAIDER_ROLE_ID` | Roles to ping. `0` = post plain `@mythicplus` text instead. |
| `MYTHICPLUS_CHANNEL_IDS` / `RAIDER_CHANNEL_IDS` | Where each group's notification is posted. Empty = reply in the channel the tag came from. |

Listening and posting are independent, so a tag in `#general` can ping `@raider` over in
`#raid-planning`. Cross-channel notifications include a jump link back to the original message.
A message tagging both groups sends one combined notification per destination channel — a channel
listed for both groups gets a single message naming both, never two.

### Troubleshooting: notifications fail with 403

If slash commands work in a channel but the listener gets a `403` there, the difference is that
slash command replies use the interaction token and ignore the bot's channel permissions, while
the listener posts as the bot. Grant the bot **View Channel**, **Send Messages**,
**Read Message History**, and **Mention @everyone, @here and All Roles** in that channel's
permission overwrites. Use `/ping_role` to verify — it posts through the same path as the
listener and reports the exact Discord error code back to you privately.

---

## Project Structure

```
drama-emcee/
│
├── main.py                        # Entry point — run this to start the bot
├── bot.py                         # Bot init: loads Cogs, registers events, starts client
├── requirements.txt
│
├── configs/                       # Connection secrets (gitignored — see *_example.py files)
├── cogs/                          # Discord command modules (one file per feature group)
├── services/                      # Business logic & external API integrations
├── tasks/                         # Background / scheduled tasks
└── tests/                         # Unit tests (pytest)

```

---

## Setup

### 1. Create a virtual environment and install dependencies

```bash
python3 -m venv .venv
.venv/bin/pip3 install -r requirements.txt
```

Or use the Makefile shortcut:

```bash
make install
```

### 2. Create config files

Copy each example file in `configs/` and fill in your credentials:

```bash
cp configs/blizz_conf_example.py    configs/blizz_conf.py
cp configs/discord_conf_example.py  configs/discord_conf.py
cp configs/redis_conf_example.py    configs/redis_conf.py
```

Edit each file with your:
- **Battle.net** client ID and secret (from [develop.battle.net](https://develop.battle.net/))
- **Discord** bot token and webhook URL
- **Discord** keyword notifier settings — `NOTIFIER_CHANNEL_IDS` (channels to watch),
  `MYTHICPLUS_ROLE_ID` / `RAIDER_ROLE_ID` (roles to ping), and `MYTHICPLUS_CHANNEL_IDS` /
  `RAIDER_CHANNEL_IDS` (where each group posts); leave the lists empty and the IDs at `0`
  to disable the feature — see [Keyword Notifier](#keyword-notifier) for details
- **Redis** hostname, port, username, and password

### 3. Run an initial profession sync

Before the recipe commands have any data, run the sync task:

```bash
python -m tasks.profession_sync
```

This fetches the full guild roster and every member's profession data from Battle.net, then builds searchable recipe indexes in Redis. It posts a completion message to your Discord webhook when done.

### 4. Start the bot

```bash
python main.py
```

---

## Adding a New Feature

1. Create a new file in `cogs/`, e.g. `cogs/raiding.py`, following the pattern in `cogs/general.py`.
2. Register it in the `COGS` list in `bot.py`.
3. If the feature needs new API calls or data logic, add modules to `services/`.
4. If it needs a scheduled/batch task, add a module to `tasks/`.

---

## Running the Profession Sync on a Schedule

The sync script is designed to be run via cron or any scheduler:

```bash
# Example: run every day at 3 AM
0 3 * * * cd /path/to/drama-emcee && python -m tasks.profession_sync
```

---

## Running Tests

The test suite uses `pytest` with mocked dependencies — no live Redis or Battle.net connection is required.

### Option 1 — Docker (recommended, cross-platform)

Works identically on Windows, macOS, and Linux. Requires [Docker](https://docs.docker.com/get-docker/) to be installed.

```bash
docker build -t drama-emcee-test .
docker run --rm drama-emcee-test
```

Or via the Makefile shortcut:

```bash
make test
```

### Option 2 — Local Python (Mac / Linux fast path)

Requires Python 3. The Makefile manages a local virtualenv at `.venv/` automatically — no manual `source` step needed.

```bash
make test-local
# creates .venv/ if absent, installs deps into it, then runs: python3 -m pytest tests/ -v
```

To set up the virtualenv and install dependencies without running tests:

```bash
make install
```

### Option 3 — GitHub Actions (automatic, on push / PR)

Tests run automatically in CI on every push and pull request to `main`. No local setup needed — just open a PR and the workflow will report results. See `.github/workflows/test.yml`.
