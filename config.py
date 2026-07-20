"""Configuration, read from environment variables.

Two ways to define boards:

1. Single board (the common case): set BOARD_CHANNEL_ID (+ optional BOARD_TITLE,
   BOARD_COLOR, BOARD_BLURB). You get one board with key "board".

2. Multiple boards: point BOARDS_CONFIG at a JSON file like boards.example.json.
   Each top-level key is a board; the env single-board vars are ignored.

Copy .env.example to .env and fill it in, or export the vars yourself.
"""
import json
import os


def _env(name, default=None, required=False):
    val = os.environ.get(name, default)
    if required and not val:
        raise SystemExit(
            "Missing required environment variable: {}\n"
            "Copy .env.example to .env and fill it in.".format(name)
        )
    return val


def _int_env(name, default):
    raw = os.environ.get(name)
    if raw in (None, ""):
        return default
    try:
        return int(raw)
    except ValueError:
        raise SystemExit("{} must be an integer, got: {!r}".format(name, raw))


def _bool_env(name, default=False):
    raw = os.environ.get(name)
    if raw in (None, ""):
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _color(raw, default=0x3BA7FF):
    if raw in (None, ""):
        return default
    if isinstance(raw, int):
        return raw
    return int(str(raw), 16)


# --- Discord ----------------------------------------------------------------
TOKEN = _env("DISCORD_TOKEN", required=True)
# Only used to prettify the link placeholder in the Add modal.
GUILD_ID = _int_env("GUILD_ID", 0)

# --- Behaviour --------------------------------------------------------------
# Ticked-done projects auto-delete after this many days. 0 = keep forever.
DONE_TTL_DAYS = float(_env("DONE_TTL_DAYS", "5"))
DONE_TTL = int(DONE_TTL_DAYS * 86400)
# Keep each Discord message under the ~40-component cap.
PAGE_BUDGET = _int_env("PAGE_BUDGET", 39)
# Channel guard: delete stray human messages posted in a board channel. Off by
# default. Needs the bot to have Manage Messages in those channels.
GUARD_ENABLED = _bool_env("GUARD_ENABLED", False)
# Needed for the "Lead" feature (search members by name) and clickable @mentions
# for members. This is a privileged intent: also enable it in the Dev Portal.
MEMBERS_INTENT = _bool_env("MEMBERS_INTENT", False)

# Where per-board JSON state files live.
DATA_DIR = _env("DATA_DIR", os.path.join(os.getcwd(), "data"))

# --- Webhook (optional, off unless a secret is set) -------------------------
WEBHOOK_SECRET = _env("WEBHOOK_SECRET", "")
WEBHOOK_ENABLED = bool(WEBHOOK_SECRET)
WEBHOOK_HOST = _env("WEBHOOK_HOST", "0.0.0.0")
WEBHOOK_PORT = _int_env("WEBHOOK_PORT", 8099)


# --- Boards -----------------------------------------------------------------
def _load_boards():
    cfg_path = os.environ.get("BOARDS_CONFIG")
    boards = {}
    if cfg_path:
        with open(cfg_path, encoding="utf-8") as f:
            raw = json.load(f)
        for key, b in raw.items():
            boards[key] = _normalize_board(key, b)
        if not boards:
            raise SystemExit("BOARDS_CONFIG has no boards in it.")
        return boards

    # single board from env
    key = _env("BOARD_KEY", "board")
    boards[key] = _normalize_board(key, {
        "title": _env("BOARD_TITLE", "Projects"),
        "color": _env("BOARD_COLOR", "0x3BA7FF"),
        "blurb": _env("BOARD_BLURB",
                      "Grab one with \U0001F64B Take and get to work. "
                      "Anyone can add a new one with the Add button below."),
        "channel_id": _int_env("BOARD_CHANNEL_ID", 0) or None,
    })
    return boards


def _normalize_board(key, b):
    if not key.replace("_", "").isalnum() or not key.islower():
        raise SystemExit(
            "Board key {!r} must be lowercase letters/digits/underscores "
            "(it becomes part of Discord custom_ids).".format(key)
        )
    ch = b.get("channel_id")
    return {
        "key": key,
        "title": b.get("title", "Projects"),
        "color": _color(b.get("color")),
        "blurb": b.get("blurb", "Grab one with \U0001F64B Take and get to work."),
        "channel_id": int(ch) if ch else None,
        "path": os.path.join(DATA_DIR, "{}.json".format(key)),
    }


BOARDS = _load_boards()
