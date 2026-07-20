"""Standalone Discord project/to-do board bot.

Fill in .env (see .env.example), then `python bot.py` or `docker compose up`.
It posts one board (or several) in the channels you choose and keeps them live
with buttons: Add / Take / Leave / Status / Priority / Lead / Edit / Delete.

Slash commands: /add, /take, /mine, /boardpost.
"""
import logging

import discord
from discord import app_commands

import config
import board

try:
    import webhook
except ImportError:  # aiohttp not installed and webhook not used
    webhook = None

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("bot")


def _intents():
    intents = discord.Intents.default()
    if config.MEMBERS_INTENT:
        intents.members = True  # for the Lead search + member @mentions
    return intents


class BoardBot(discord.Client):
    def __init__(self):
        super().__init__(intents=_intents())
        self.tree = app_commands.CommandTree(self)
        self._started = False

    async def setup_hook(self):
        # Register dynamic buttons so they keep working after restarts.
        self.add_dynamic_items(board.TakeButton, board.ActBtn)
        _register_commands(self)
        await self.tree.sync()

    async def on_ready(self):
        log.info("logged in as %s (%s)", self.user, self.user.id)
        if self._started:
            return
        self._started = True

        board.reindex()
        for kind in config.BOARDS:
            await board.refresh(self, kind)
        log.info("boards ready: %s", ", ".join(config.BOARDS))

        self.loop.create_task(board.cleanup_loop(self))

        if config.WEBHOOK_ENABLED:
            if webhook is None:
                log.warning("WEBHOOK_SECRET is set but aiohttp is not installed; "
                            "run `pip install aiohttp`. Skipping webhook.")
            else:
                await webhook.start(self)
        else:
            log.info("webhook disabled (set WEBHOOK_SECRET to enable)")

    async def on_message(self, message):
        if message.author.bot:
            return
        await board.guard(self, message)


def _resolve_kind(interaction):
    """Which board does this channel belong to? Falls back to the only board."""
    kind = board.channel_kind(interaction.channel_id)
    if kind is None and len(config.BOARDS) == 1:
        kind = next(iter(config.BOARDS))
    return kind


def _register_commands(bot):
    @bot.tree.command(name="add", description="Add a project (use it in a board channel)")
    async def add_cmd(interaction: discord.Interaction):
        kind = _resolve_kind(interaction)
        if kind is None:
            await interaction.response.send_message(
                "Use this in a board channel.", ephemeral=True)
            return
        await interaction.response.send_modal(board.ProjectAddModal(kind))

    @bot.tree.command(name="take", description="Claim a project (use it in a board channel)")
    async def take_cmd(interaction: discord.Interaction):
        kind = _resolve_kind(interaction)
        if kind is None:
            await interaction.response.send_message(
                "Use this in a board channel.", ephemeral=True)
            return
        await board.handle(interaction, kind, "take")

    @bot.tree.command(name="mine", description="Show the projects you are on")
    async def mine_cmd(interaction: discord.Interaction):
        await interaction.response.send_message(
            board.mine_text(interaction.user.id), ephemeral=True)

    @bot.tree.command(name="boardpost", description="(Admin) Post/move a board to this channel")
    @app_commands.describe(board_key="Which board (only needed if you run more than one)")
    async def boardpost_cmd(interaction: discord.Interaction, board_key: str = ""):
        keys = list(config.BOARDS)
        kind = board_key or (keys[0] if len(keys) == 1 else "")
        if kind not in config.BOARDS:
            await interaction.response.send_message(
                "Pick a board: {}".format(", ".join("`{}`".format(k) for k in keys)),
                ephemeral=True)
            return
        await board.post_here(interaction, kind)

    @boardpost_cmd.autocomplete("board_key")
    async def _boardpost_ac(interaction, current):
        cur = (current or "").lower()
        return [app_commands.Choice(name=config.BOARDS[k]["title"], value=k)
                for k in config.BOARDS if cur in k.lower()][:25]


def main():
    channelless = [k for k, b in config.BOARDS.items() if not b.get("channel_id")]
    if channelless and not config.WEBHOOK_ENABLED:
        log.warning("boards with no channel_id yet: %s "
                    "(set the channel in config or run /boardpost in the channel)",
                    ", ".join(channelless))
    BoardBot().run(config.TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
