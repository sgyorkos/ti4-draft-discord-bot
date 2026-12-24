"""Drive the Discord command handlers with a stand-in context."""

import asyncio
from types import SimpleNamespace

import pytest
from discord.ext import commands
from helpers import CHANNEL, current_picker, current_voter, next_pick

import drafter
from draft import DraftError, faction_pool


@pytest.fixture(autouse=True)
def isolated_bot(tmp_path, monkeypatch):
    async def name(player_id):
        return f"player-{player_id}".ljust(32, "x")  # Discord's longest name

    monkeypatch.setattr(drafter, "DATA_DIR", tmp_path)
    monkeypatch.setattr(drafter, "player_name", name)
    drafter.active_drafts.clear()
    return tmp_path


sent: list[str] = []


MODERATOR = 99


def run(command: str, user: int, *args, fail_on: str | None = None):
    async def send(message):
        assert len(message) <= 2000, "Discord would reject this message"
        if fail_on and fail_on in message:
            raise RuntimeError("Discord is down")
        sent.append(message)

    ctx = SimpleNamespace(
        send=send,
        channel=SimpleNamespace(
            id=CHANNEL,
            permissions_for=lambda member: SimpleNamespace(
                manage_channels=member.id == MODERATOR
            ),
        ),
        author=SimpleNamespace(id=user, mention=f"<@{user}>"),
    )
    sent.clear()
    asyncio.run(drafter.bot.get_command(command).callback(ctx, *args))
    return "\n".join(sent)


def open_draft(count: int):
    run("startdraft", 1)
    for user in range(1, count + 1):
        run("join", user)
    return drafter.active_drafts[CHANNEL]


def restart():
    """Simulate a bot restart followed by !load."""
    drafter.active_drafts.clear()
    run("load", 1)
    return drafter.active_drafts[CHANNEL]


@pytest.mark.parametrize("sets", ["", "base"])
@pytest.mark.parametrize("count", range(2, 9))
def test_full_draft_with_a_restart_before_every_turn(
    count, sets, isolated_bot, monkeypatch
):
    monkeypatch.setattr(drafter, "FACTION_POOL", faction_pool(sets))
    open_draft(count)
    run("start", 1)
    draft = restart()
    taken = set()
    for user in list(draft.players):
        hand = restart().player_factions[user]
        choice = next(f for f in hand if f not in taken)
        taken.add(choice)
        run("select", user, choice, next(f for f in hand if f != choice))
    while (draft := restart()).phase == 2:
        run("vote", current_voter(draft), min(draft.optional_factions))
    while CHANNEL in drafter.active_drafts:
        draft = restart()
        run("status", 1)
        run("list", 1)
        kind, value = next_pick(draft)
        reply = run("pick", current_picker(draft), kind, str(value))
    assert "Draft complete!" in reply
    assert not list(isolated_bot.iterdir())


def test_startdraft_keeps_a_resumable_save():
    open_draft(3)
    drafter.active_drafts.clear()
    with pytest.raises(DraftError, match="saved draft"):
        run("startdraft", 2)
    assert restart().players == [1, 2, 3]


def test_only_the_creator_can_cancel():
    open_draft(2)
    with pytest.raises(DraftError, match="can cancel"):
        run("cancel", 2)
    drafter.active_drafts.clear()  # cancelling also works on a saved draft
    assert run("cancel", 1) == "Draft cancelled."
    run("startdraft", 2)


def test_moderator_can_cancel():
    open_draft(2)
    assert run("cancel", MODERATOR) == "Draft cancelled."


def test_results_survive_a_failed_send(isolated_bot):
    open_draft(2)
    run("start", 1)
    draft = drafter.active_drafts[CHANNEL]
    draft.player_factions = {1: [1, 2, 3, 4], 2: [1, 2, 6, 7]}
    run("select", 1, 1, 2)
    run("select", 2, 2, 1)
    for _ in range(5):
        kind, value = next_pick(draft)
        run("pick", current_picker(draft), kind, str(value))
    kind, value = next_pick(draft)
    with pytest.raises(RuntimeError):
        run("pick", current_picker(draft), kind, str(value), fail_on="Draft complete")

    restart()
    assert "Draft complete!" in run("status", 1)
    assert CHANNEL not in drafter.active_drafts
    assert not list(isolated_bot.iterdir())


def test_voting_is_announced_once_when_selections_overlap():
    open_draft(2)
    run("start", 1)
    draft = drafter.active_drafts[CHANNEL]
    draft.player_factions = {1: [1, 2, 3, 4], 2: [5, 6, 7, 8]}
    messages = []

    async def send(message):
        messages.append(message)
        await asyncio.sleep(0)  # let the other command run, as a real send would

    async def both():
        select = drafter.bot.get_command("select").callback
        await asyncio.gather(
            *(
                select(
                    SimpleNamespace(
                        send=send,
                        channel=SimpleNamespace(id=CHANNEL),
                        author=SimpleNamespace(id=user, mention=f"<@{user}>"),
                    ),
                    *draft.player_factions[user][:2],
                )
                for user in (1, 2)
            )
        )

    asyncio.run(both())
    assert sum("Moving to Phase 2" in message for message in messages) == 1


def test_cancel_discards_an_unreadable_save(isolated_bot):
    (isolated_bot / f"draft_{CHANNEL}.json").write_text("{not json")
    assert "unreadable" in run("cancel", 5)
    run("startdraft", 5)


def test_leave():
    open_draft(3)
    run("leave", 2)
    assert restart().players == [1, 3]
    run("start", 1)
    with pytest.raises(DraftError, match="can't leave"):
        run("leave", 1)


def test_outsider_cannot_start():
    open_draft(2)
    with pytest.raises(DraftError, match="not part"):
        run("start", 9)


@pytest.mark.parametrize(
    ("error", "reply"),
    [
        (commands.BadArgument(), "Usage: !select <faction_index>"),
        (commands.ExpectedClosingQuoteError('"'), "Usage: !select"),
        (commands.CommandInvokeError(DraftError("Nope")), "Nope"),
        (commands.CommandInvokeError(RuntimeError()), "Something went wrong"),
    ],
)
def test_error_replies(error, reply):
    messages = []

    async def send(message):
        messages.append(message)

    ctx = SimpleNamespace(send=send, command=drafter.bot.get_command("select"))
    asyncio.run(drafter.on_command_error(ctx, error))
    assert messages[0].startswith(reply)
