"""Run !as through discord.py's real command processing."""

import asyncio
from types import SimpleNamespace

import discord
import pytest
from helpers import CHANNEL, next_pick

import drafter
import testmode

TESTER = 111111111111111111


@pytest.fixture
def chat(tmp_path, monkeypatch):
    """Returns a function that sends messages to the bot and returns replies."""
    sent = []

    async def send(self, content=None, **kwargs):
        sent.append(content)

    monkeypatch.setattr(drafter, "DATA_DIR", tmp_path)
    monkeypatch.setattr(discord.abc.Messageable, "send", send)
    drafter.active_drafts.clear()
    bot = drafter.bot
    state = bot._connection
    monkeypatch.setattr(state, "user", SimpleNamespace(id=42))
    guild = discord.Guild(data={"id": 1, "name": "test"}, state=state)
    channel = discord.TextChannel(
        state=state,
        guild=guild,
        data={"id": CHANNEL, "type": 0, "name": "draft", "position": 0},
    )
    monkeypatch.setattr(bot, "get_user", lambda _: SimpleNamespace(name="me"))
    testmode.setup(bot, TESTER)

    def say(*lines: str, user: int = TESTER) -> str:
        async def run():
            monkeypatch.setattr(bot, "loop", asyncio.get_running_loop())
            for line in lines:
                author = {"id": user, "username": "me", "discriminator": "0"}
                data = {
                    "id": 5,
                    "type": 0,
                    "content": line,
                    "author": author | {"avatar": None},
                    "attachments": [],
                    "embeds": [],
                    "edited_timestamp": None,
                    "pinned": False,
                    "mention_everyone": False,
                    "tts": False,
                }
                message = discord.Message(state=state, channel=channel, data=data)
                await bot.process_commands(message)
                await asyncio.sleep(0)  # let error handlers reply

        sent.clear()
        asyncio.run(run())
        return "\n".join(sent)

    yield say
    bot.remove_command("as")


def test_one_account_can_play_a_whole_draft(chat):
    chat("!startdraft", "!join", "!as 2 join", "!start")
    draft = drafter.active_drafts[CHANNEL]
    draft.player_factions = {TESTER: [1, 2, 3, 4], 2: [5, 6, 7, 8]}
    chat("!select 1 2", "!as 2 select 5 6")

    def command(player_id: int, text: str) -> str:
        return f"!{text}" if player_id == TESTER else f"!as {player_id} {text}"

    while draft.phase == 2:
        voter = draft.draft_order[draft.current_voter]
        chat(command(voter, f"vote {min(draft.optional_factions)}"))
    reply = ""
    while CHANNEL in drafter.active_drafts:
        picker = draft.draft_order[draft.current_picker]
        kind, value = next_pick(draft)
        reply = chat(command(picker, f"pick {kind} {value}"))
    assert "Draft complete!" in reply
    assert "test-player-2" in reply


def test_as_is_limited_to_the_tester(chat):
    chat("!startdraft")
    assert "Only the tester" in chat("!as 2 join", user=222222222222222222)
    assert "numbered 1 to 8" in chat("!as 9 join")
    assert drafter.active_drafts[CHANNEL].players == []


def test_test_player_cannot_cancel_someone_elses_draft(chat):
    chat("!startdraft")
    assert "can cancel" in chat("!as 2 cancel")
    assert CHANNEL in drafter.active_drafts
