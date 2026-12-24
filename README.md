# TI4 Draft Discord Bot

A Discord bot for managing Twilight Imperium 4th Edition faction drafts.

## Setup

1. Create a new Discord application and bot at https://discord.com/developers/applications
2. On the bot's settings page, turn on the **Message Content Intent**
3. Copy your bot token
4. Create a `.env` file in the project root with the following content:
   ```
   DISCORD_TOKEN=your_bot_token_here
   ```
5. Install uv - https://docs.astral.sh/uv/getting-started/installation/
6. Install the required dependencies:
   ```bash
   uv sync
   ```
7. Run the bot:
   ```bash
   uv run src/drafter.py
   ```

## Configuration

These optional settings can also go in `.env`.

| Setting | Default | Meaning |
| --- | --- | --- |
| `FACTION_SETS` | all sets | Comma-separated list of `base`, `prophecy_of_kings`, `keleres`, `thunders_edge`. `base` is always included. |
| `DRAFT_DATA_DIR` | `data/` in the project | Where drafts are saved |

For example, to play without Thunder's Edge:

```
FACTION_SETS=base,prophecy_of_kings,keleres
```

## Commands

Factions are always chosen by their number, as shown by the bot.

Any time:

- `!startdraft` - Start a new draft in this channel
- `!status` - Show the phase, whose turn it is, and the picks so far. If posting
  the final results failed, this posts them again.
- `!list` - Show your factions (Phase 1) or what is still available
- `!load` - Resume this channel's saved draft after the bot restarts
- `!cancel` - Cancel the draft (the person who ran `!startdraft`, or someone who
  can manage channels)
- `!help` - List the commands

Before the draft starts (2 to 8 players):

- `!join` - Join the draft
- `!leave` - Leave the draft
- `!start` - Deal factions and map slices and begin (players only)
- `!start te` - Same, with Thunder's Edge tiles added to the map slices

Phase 1, choosing factions:

- `!select <faction> <optional faction>` - From your four factions, put one in
  the draft and offer a second for the vote
- `!regenerate-slices` - Deal a new set of map slices

Phase 2, voting:

- `!vote <faction>` - Vote for an optional faction, in turn order. Two votes add
  it to the draft.

Phase 3, snake draft:

- `!pick <faction|slice|location|strategy> <number>` - Make one pick on your
  turn. You get four turns: one faction, one slice, one location and one
  strategy order.

## Map slices

The bot deals one slice per player: 3 blue and 2 red system tiles from the Base
Game and Prophecy of Kings, with no tile used twice. `!start te` adds the
Thunder's Edge tiles to that pool; its space stations count toward a slice's
value like planets. It picks the most even of many random deals, comparing each
slice's optimal value (every planet counted at its higher number). A slice never
holds two wormholes of the same kind.

The bot does not assign positions within a slice. Players place their own tiles.

## Rules worth knowing

- Two players can't put the same faction in the draft, and a faction can only be
  picked once.
- With many players and few faction sets, some factions appear in more than one
  hand. Every hand always has at least one faction nobody else holds.
- A draft is saved after every change and its save is deleted once the final
  results are posted or it is cancelled.

## Testing with one account

Set `TEST_USER_ID` in `.env` to your Discord user ID (turn on Developer Mode,
then right-click your name and copy the ID) and restart the bot. You can then
run any command as a made-up player numbered 1 to 8, alongside yourself:

```
!startdraft
!join
!as 2 join
!start
!select 4 9
!as 2 select 12 20
```

Use the faction numbers the bot dealt. Test players appear as `<@2>` in turn
messages; answer for them with `!as 2 vote ...` or `!as 2 pick ...`. Use a test
server, and remove the setting when you're done.

## Development

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
```

The draft rules are in `src/draft.py`; the Discord commands are in
`src/drafter.py`.
