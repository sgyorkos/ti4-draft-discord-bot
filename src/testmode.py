"""Manual testing with one Discord account: `!as <number> <command>`.

Only loaded when TEST_USER_ID is set, and only that user can use it.
"""

import copy

from discord.ext import commands

from draft import MAX_PLAYERS, DraftError


def is_test_player(player_id: int) -> bool:
    # Real Discord IDs are far larger than this
    return 1 <= player_id <= MAX_PLAYERS


class TestPlayer:
    """Just enough of a Discord user to run a command as."""

    bot = False  # discord.py ignores commands from bots

    def __init__(self, number: int):
        self.id = number
        self.mention = f"test-player-{number}"


def setup(bot: commands.Bot, tester_id: int):
    @bot.command(name="as")
    async def play_as(ctx, number: int, *, command: str):
        """Run a command as a made-up player (testing only)."""
        if ctx.author.id != tester_id:
            raise DraftError("Only the tester can use !as.")
        if not is_test_player(number):
            raise DraftError(f"Test players are numbered 1 to {MAX_PLAYERS}.")
        message = copy.copy(ctx.message)
        message.author = TestPlayer(number)
        message.content = f"{ctx.prefix}{command.removeprefix(ctx.prefix)}"
        await bot.process_commands(message)
