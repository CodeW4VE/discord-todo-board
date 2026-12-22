# Discord To-Do Board

[![License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

A self-hosted Discord bot that keeps a project board in a channel. Everyone edits it with buttons, and the state is a JSON file: no database and no web panel.

*[Leer en español](README_es.md)*

![The board in Discord: cards with status, priority, category, lead and helpers, each with its own Take button, plus the action row below.](docs/board.png)

## Features

- One pinned-style board per channel, rebuilt live as people act on it.
- Buttons for everyone: **Add · Take · Leave · Status · Priority · Edit**.
  Admin-only: **Lead · Delete**.
- **Statuses** (In progress · 🆕 Up for grabs · Done), **priorities**
  (High · Stand by · Low) that sort the list, **categories**, a
  **lead** and multiple **helpers** per project, a location field and a link.
- **Auto emoji** per card (from the name, a `:shortcode:`, or a pasted emoji).
- Done tasks strike through and **auto-delete after N days** (configurable).
- Slash commands: `/add`, `/take`, `/mine`, `/boardpost`.
- Run **one board** or **several** (e.g. Build + Decoration) from one bot.
- **Optional HTTP webhook** to add tasks from outside Discord (off by default).
- **Optional channel guard** that deletes stray chatter in a board channel.

## Quick start (Docker)

```bash
git clone https://github.com/CodeW4VE/discord-todo-board.git
cd discord-todo-board
cp .env.example .env      # then edit it (token + channel id)
docker compose up -d
```

## Quick start (no Docker)

```bash
pip install -r requirements.txt
cp .env.example .env      # edit it
python bot.py
```

## Get the two required values

1. **Bot token**: [Discord Developer Portal](https://discord.com/developers/applications)
   → your app → *Bot* → *Reset Token*. Invite the bot with the *bot* +
   *applications.commands* scopes and permission to send messages / embed links
   in the channel.
2. **Channel ID**: in Discord, *Settings → Advanced → Developer Mode* on, then
   right-click the channel → *Copy Channel ID*.

Put both in `.env` (`DISCORD_TOKEN`, `BOARD_CHANNEL_ID`) and start the bot. It
posts the board on its own.

## Configuration

All via environment variables (see `.env.example`):

| Variable | Default | What |
|---|---|---|
| `DISCORD_TOKEN` | – (required) | Bot token |
| `BOARD_CHANNEL_ID` | – | Channel for the single board |
| `BOARD_TITLE` | `Projects` | Board heading |
| `BOARD_COLOR` | `0x3BA7FF` | Accent color (hex) |
| `BOARD_BLURB` | … | Intro line under the title |
| `BOARDS_CONFIG` | – | Path to a JSON file for **multiple** boards |
| `DONE_TTL_DAYS` | `5` | Auto-delete done tasks after N days (`0` = never) |
| `DATA_DIR` | `./data` | Where the JSON state lives |
| `GUARD_ENABLED` | `false` | Delete stray messages in board channels |
| `MEMBERS_INTENT` | `false` | Needed for the **Lead** search + @mentions |
| `WEBHOOK_SECRET` | – | Set to enable the HTTP webhook |
| `WEBHOOK_HOST` / `WEBHOOK_PORT` | `0.0.0.0` / `8099` | Webhook bind |

## Multiple boards

Set `BOARDS_CONFIG=boards.json` and describe each board (see
`boards.example.json`):

```json
{
  "build": { "title": "🏗️ Build Projects", "color": "0xE0533D", "channel_id": 111... },
  "deco":  { "title": "🎨 Decoration",      "color": "0xC792EA", "channel_id": 222... }
}
```

Each key becomes part of the button IDs, so keep it lowercase `a-z0-9_`.

## Webhook (optional, off by default)

Set `WEBHOOK_SECRET` to a long random string to turn it on. Then:

```bash
curl -X POST http://your-host:8099/task \
  -H "Authorization: Bearer YOUR_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"name": "Fix the piston bolt", "priority": "high", "desc": "north wall"}'
```

Target a specific board with `POST /task/<board-key>`. Anyone with the secret
can add tasks, so **only expose it behind HTTPS** and rotate it if it leaks.

## Notes on permissions / intents

- The bot needs **Send Messages** and **Embed Links** in the board channel.
- **Lead** and clickable member @mentions need the *Server Members* privileged
  intent: set `MEMBERS_INTENT=true` **and** toggle it on in the Dev Portal.
- **Channel guard** (`GUARD_ENABLED=true`) needs **Manage Messages** in those
  channels.

## License

[MIT](LICENSE)
