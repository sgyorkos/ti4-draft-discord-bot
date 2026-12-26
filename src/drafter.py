import logging
import os
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

import testmode
from draft import Draft, DraftError, faction_label, faction_pool
from slices import describe_slice

# Load environment variables
load_dotenv()

DATA_DIR = Path(
    os.getenv("DRAFT_DATA_DIR") or Path(__file__).resolve().parent.parent / "data"
)

FACTION_POOL = faction_pool(os.getenv("FACTION_SETS"))

# Bot configuration
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

log = logging.getLogger("discord.drafter")

# Draft state
active_drafts: dict[int, Draft] = {}

LOCATION_HELP = "(1 is the top of the map, 2 is the next clockwise, and so on)"
PICK_HELP = (
    "Use !pick <faction/slice/location/strategy> <value> to make your selection."
)


PHASE_NAMES = {
    0: "Waiting for players",
    1: "Phase 1: choosing factions",
    2: "Phase 2: voting",
    3: "Phase 3: snake draft",
}


def get_draft(ctx) -> Draft:
    if ctx.channel.id not in active_drafts:
        raise DraftError(
            "No draft is currently in progress. Use !startdraft to start one!"
        )
    return active_drafts[ctx.channel.id]


async def player_name(player_id: int) -> str:
    if testmode.is_test_player(player_id):
        return f"test-player-{player_id}"
    user = bot.get_user(player_id) or await bot.fetch_user(player_id)
    return user.name


def can_manage_channels(ctx) -> bool:
    if testmode.is_test_player(ctx.author.id):
        return False
    return ctx.channel.permissions_for(ctx.author).manage_channels


def factions_line(label: str, indices) -> str:
    return f"{label}: " + (", ".join(map(faction_label, sorted(indices))) or "None")


def numbers_line(label: str, numbers) -> str:
    return f"{label}: " + (", ".join(map(str, numbers)) or "None")


def slice_messages(draft: Draft) -> list[str]:
    """One message per unpicked slice, to stay under Discord's length limit."""
    return [describe_slice(i, draft.slices[i - 1]) for i in draft.available_slices]


async def send_all(ctx, messages):
    for message in messages:
        await ctx.send(message)


def board_lines(draft: Draft, choices: dict | None = None) -> list[str]:
    """What's still on offer, limited to what `choices` hasn't filled yet."""
    lines = []
    if choices is None or choices["faction"] is None:
        taken = {c["faction"] for c in draft.player_choices.values()}
        lines.append(factions_line("Available factions", draft.final_factions - taken))
    if choices is None or choices["slice"] is None:
        lines.append(numbers_line("Available slices", draft.available_slices))
    if choices is None or choices["location"] is None:
        lines.append(
            numbers_line(
                f"Available locations {LOCATION_HELP}", draft.available_locations
            )
        )
    if choices is None or choices["strategy"] is None:
        lines.append(
            numbers_line("Available strategy orders", draft.available_strategies)
        )
    return lines


async def order_lines(title: str, draft: Draft) -> list[str]:
    lines = [f"{title}:"]
    for position, player_id in enumerate(draft.draft_order, 1):
        lines.append(f"{position}. {await player_name(player_id)}")
    return lines


@bot.event
async def on_ready():
    print(f"{bot.user} has connected to Discord!")


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.UserInputError):
        await ctx.send(f"Usage: !{ctx.command.name} {ctx.command.signature}")
        return
    original = getattr(error, "original", error)
    if isinstance(original, DraftError):
        await ctx.send(str(original))
        return
    log.error("Command %s failed", ctx.command, exc_info=original)
    await ctx.send("Something went wrong with that command. Check the bot's log.")


@bot.command(name="startdraft")
async def start_draft(ctx):
    """Start a new TI4 faction draft."""
    if ctx.channel.id in active_drafts:
        raise DraftError("A draft is already in progress in this channel!")
    if Draft.exists(ctx.channel.id, DATA_DIR):
        raise DraftError(
            "This channel has a saved draft. Use !load to resume it, or !cancel "
            "to discard it."
        )
    draft = Draft(channel_id=ctx.channel.id, creator_id=ctx.author.id)
    draft.save(DATA_DIR)
    active_drafts[ctx.channel.id] = draft
    await ctx.send("TI4 Faction Draft started! Use !join to join the draft.")


@bot.command(name="join")
async def join_draft(ctx):
    """Join the current draft."""
    draft = get_draft(ctx)
    draft.join(ctx.author.id)
    draft.save(DATA_DIR)
    await ctx.send(
        f"{ctx.author.mention} has joined the draft! ({len(draft.players)} players). "
        "To start the draft, run the command !start"
    )


@bot.command(name="leave")
async def leave_draft(ctx):
    """Leave a draft that hasn't started yet."""
    draft = get_draft(ctx)
    draft.leave(ctx.author.id)
    draft.save(DATA_DIR)
    await ctx.send(
        f"{ctx.author.mention} has left the draft. ({len(draft.players)} players)"
    )


@bot.command(name="cancel")
async def cancel_draft(ctx):
    """Cancel this channel's draft and delete its save."""
    draft = active_drafts.get(ctx.channel.id)
    if draft is None:
        try:
            draft = Draft.load(ctx.channel.id, DATA_DIR)
        except DraftError:
            Draft(channel_id=ctx.channel.id).delete(DATA_DIR)
            await ctx.send("Discarded an unreadable saved draft.")
            return
    if draft is None:
        raise DraftError("There's no draft to cancel.")
    if ctx.author.id != draft.creator_id and not can_manage_channels(ctx):
        raise DraftError(
            f"Only <@{draft.creator_id}>, who started this draft, or someone who "
            "can manage channels can cancel it."
        )
    draft.delete(DATA_DIR)
    active_drafts.pop(ctx.channel.id, None)
    await ctx.send("Draft cancelled.")


@bot.command(name="status")
async def draft_status(ctx):
    """Show the phase, whose turn it is, and the picks so far."""
    draft = get_draft(ctx)
    if draft.is_complete:
        # Posting the results failed earlier, so try again
        await finish_draft(ctx, draft)
        return
    names = {player_id: await player_name(player_id) for player_id in draft.players}
    lines = [
        PHASE_NAMES[draft.phase],
        "Players: " + (", ".join(names.values()) or "None yet"),
    ]
    if draft.phase == 1:
        waiting = [
            name for pid, name in names.items() if pid not in draft.selected_factions
        ]
        lines.append("Waiting on: " + ", ".join(waiting))
    elif draft.phase == 2:
        lines.append(f"Turn to vote: {names[draft.draft_order[draft.current_voter]]}")
    elif draft.phase == 3:
        lines.append(f"Turn to pick: {names[draft.draft_order[draft.current_picker]]}")
        for player_id in draft.draft_order:
            choices = draft.player_choices[player_id]
            faction = choices["faction"]
            lines.append(
                f"{names[player_id]}: "
                f"faction {faction_label(faction) if faction else '-'}, "
                f"slice {choices['slice'] or '-'}, "
                f"location {choices['location'] or '-'}, "
                f"strategy {choices['strategy'] or '-'}"
            )
    await ctx.send("\n".join(lines))


@bot.command(name="start")
async def start_drafting(ctx, expansion: str = ""):
    """Deal and begin. `!start te` adds Thunder's Edge map tiles."""
    draft = get_draft(ctx)
    draft.require_player(ctx.author.id)
    if expansion.lower() not in ("", "te"):
        raise DraftError(
            "Unknown option! Use !start, or !start te for Thunder's Edge tiles."
        )
    draft.start(FACTION_POOL, thunders_edge=expansion.lower() == "te")
    draft.save(DATA_DIR)

    lines = []
    for player_id in draft.players:
        lines.append(f"<@{player_id}>, your factions are:")
        lines.extend(map(faction_label, draft.player_factions[player_id]))
    lines.append(
        "Phase 1: Each player must select one faction to be selectable and one "
        "optional faction. Use !select <faction_index> <optional_faction_index>. "
        "Use !regenerate-slices to deal new slices."
    )
    slices = ["Map slices for this draft:", *slice_messages(draft)]
    await ctx.send("\n".join(lines))
    await send_all(ctx, slices)


@bot.command(name="select")
async def select_factions(ctx, faction_index: int, optional_faction_index: int):
    """Select a faction and an optional faction by index."""
    draft = get_draft(ctx)
    draft.select(ctx.author.id, faction_index, optional_faction_index)
    draft.save(DATA_DIR)
    # Read before awaiting: another command can move the draft on in the meantime
    phase = draft.phase

    await ctx.send(
        f"{ctx.author.mention} has selected {faction_label(faction_index)} as "
        f"selectable and {faction_label(optional_faction_index)} as optional."
    )
    if phase == 2:
        await announce_voting(ctx, draft)
    elif phase == 3:
        await announce_picking(ctx, draft, "Nothing is left to vote on.")


async def announce_voting(ctx, draft: Draft):
    lines = [
        "All players have made their selections! Moving to Phase 2: Voting on "
        "optional factions.",
        "Use !vote <faction_index> to vote for an optional faction. Voting will "
        "proceed in draft order. A faction needs 2 votes to be included.",
        "Optional factions available to vote for:",
    ]
    lines.extend(map(faction_label, sorted(draft.optional_factions)))
    lines.extend(await order_lines("Voting order", draft))
    lines.append(f"It's <@{draft.draft_order[draft.current_voter]}>'s turn to vote!")
    await ctx.send("\n".join(lines))


@bot.command(name="vote")
async def vote_faction(ctx, faction_index: int):
    """Vote for an optional faction by index, in draft order."""
    draft = get_draft(ctx)
    voted_in = draft.cast_vote(ctx.author.id, faction_index)
    draft.save(DATA_DIR)
    # Read before awaiting: another command can move the draft on in the meantime
    phase = draft.phase
    lines = ["The vote count is now:"]
    lines.extend(
        f"{faction_label(faction)}: {len(votes)} votes"
        for faction, votes in draft.votes.items()
    )
    lines.append(f"It's <@{draft.draft_order[draft.current_voter]}>'s turn to vote!")

    if voted_in:
        await ctx.send(
            f"{faction_label(faction_index)} has received enough votes and is now "
            "selectable!"
        )
    if phase == 3:
        await announce_picking(ctx, draft, "Voting phase complete!")
    else:
        await ctx.send("\n".join(lines))


async def announce_picking(ctx, draft: Draft, reason: str):
    lines = [
        f"{reason} Moving to Phase 3: Snake Draft for Factions, "
        "Locations, and Strategy Order."
    ]
    lines.extend(await order_lines("Draft order", draft))
    slices = slice_messages(draft)
    board = board_lines(draft)
    turn = f"It's <@{draft.draft_order[draft.current_picker]}>'s turn to pick!"
    await ctx.send("\n".join(lines))
    await send_all(ctx, slices)
    await ctx.send("\n".join([*board, PICK_HELP, turn]))


@bot.command(name="pick")
async def pick_selection(ctx, selection_type: str, value: str):
    """Pick a faction, location, or strategy order."""
    draft = get_draft(ctx)
    number = draft.pick(ctx.author.id, selection_type, value)
    draft.save(DATA_DIR)

    selection_type = selection_type.lower()
    picked = faction_label(number) if selection_type == "faction" else number
    confirmation = f"{ctx.author.mention} has selected {picked} as their "
    confirmation += f"{selection_type}."

    # Read before awaiting: another command can move the draft on in the meantime
    if draft.is_complete:
        await ctx.send(confirmation)
        await finish_draft(ctx, draft)
        return

    next_id = draft.draft_order[draft.current_picker]
    lines = board_lines(draft, draft.player_choices[next_id])
    lines.append(f"It's <@{next_id}>'s turn to pick!")
    lines.append(PICK_HELP)
    await ctx.send(confirmation)
    await ctx.send("\n".join(lines))


async def finish_draft(ctx, draft: Draft):
    """Post the results, and only then throw the draft away."""
    await announce_results(ctx, draft)
    # It may have been cancelled or replaced while the results were being sent
    if active_drafts.get(ctx.channel.id) is draft:
        draft.delete(DATA_DIR)
        del active_drafts[ctx.channel.id]


async def announce_results(ctx, draft: Draft):
    await ctx.send("Draft complete! Here are the final selections:")
    # One message per player: slices are too long to send all together
    for player_id, choices in draft.player_choices.items():
        number = choices["slice"]
        await ctx.send(
            f"{await player_name(player_id)}:\n"
            f"Faction: {faction_label(choices['faction'])}\n"
            f"Location: {choices['location']}\n"
            f"Strategy Order: {choices['strategy']}\n"
            f"{describe_slice(number, draft.slices[number - 1])}"
        )


@bot.command(name="load")
async def load_draft(ctx):
    """Load a draft state from a file."""
    if ctx.channel.id in active_drafts:
        raise DraftError("A draft is already in progress in this channel!")
    draft = Draft.load(ctx.channel.id, DATA_DIR)
    if not draft:
        raise DraftError("No saved draft found for this channel!")

    draft.save(DATA_DIR)  # keeps any slices dealt for an older save
    active_drafts[ctx.channel.id] = draft
    await ctx.send(f"Draft state loaded successfully!\nCurrent phase: {draft.phase}")


@bot.command(name="list")
async def list_factions(ctx):
    """List available factions, slices, locations, and strategies."""
    draft = get_draft(ctx)
    if draft.phase == 1:
        if ctx.author.id not in draft.player_factions:
            raise DraftError("You haven't been assigned factions yet!")
        hand = draft.player_factions[ctx.author.id]
        slices = slice_messages(draft)
        await ctx.send("Your factions: " + ", ".join(map(faction_label, hand)))
        await send_all(ctx, slices)
    elif draft.phase == 2:
        lines = [factions_line("Selectable factions", draft.final_factions)]
        if draft.optional_factions:
            lines.append(
                factions_line(
                    "Optional factions (needs votes)", draft.optional_factions
                )
            )
        await ctx.send("\n".join(lines))
    elif draft.phase == 3:
        slices = slice_messages(draft)
        await ctx.send("\n".join(board_lines(draft)))
        await send_all(ctx, slices)
    else:
        raise DraftError(
            "The draft hasn't started yet. Use !status to see who has joined."
        )


@bot.command(name="regenerate-slices")
async def regenerate_slices(ctx):
    """Deal a new set of map slices."""
    draft = get_draft(ctx)
    draft.require_player(ctx.author.id)
    if draft.phase != 1:
        raise DraftError("You can only regenerate the slices in Phase 1!")
    draft.deal_slices()
    draft.save(DATA_DIR)
    await send_all(ctx, ["New map slices:", *slice_messages(draft)])


if os.getenv("TEST_USER_ID"):
    testmode.setup(bot, int(os.environ["TEST_USER_ID"]))


def main():
    # Get the token from environment variable
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        print("Error: DISCORD_TOKEN environment variable not set!")
        return

    bot.run(token)


if __name__ == "__main__":
    main()
