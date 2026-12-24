# TI4 Draft Discord Bot

A Discord bot for managing Twilight Imperium 4th Edition faction drafts.

## Setup

1. Create a new Discord application and bot at https://discord.com/developers/applications
2. Copy your bot token
3. Create a `.env` file in the project root with the following content:
   ```
   DISCORD_TOKEN=your_bot_token_here
   ```
4. Install uv - https://docs.astral.sh/uv/getting-started/installation/
5. Install the required dependencies:
   ```bash
   uv sync
   ```
6. Run the bot:
   ```bash
   python src/drafter.py
   ```

## Commands

- `!startdraft` - Start a new faction draft
- `!list` - List what is still available
- `!load` - Resume the saved draft for this channel

Phase 0 commands:
- `!join` - Join the current draft
- `!start` - Begin the drafting process (2 to 8 players)
- `!start te` - Same, with Thunder's Edge tiles added to the map slices

Phase 1 commands:
- `!select <faction> <optional faction>` - Select two factions, one to put in the draft and one to optionally be added
- `!regenerate-slices` - Deal a new set of map slices

Phase 2 commands:
- `!vote <faction>` - The faction you are voting on

Phase 3 commands:
- `!pick <faction|slice|location|strategy> <number>` - Make one pick during your turn

The bot will automatically track turns and available factions, and will announce when the draft is complete.

## Map slices

The bot deals one slice per player: 3 blue and 2 red system tiles from the Base
Game and Prophecy of Kings, with no tile used twice. `!start te` adds the
Thunder's Edge tiles to that pool; its space stations count toward a slice's
value like planets. It picks the most even of
many random deals, comparing each slice's optimal value (every planet counted at
its higher number). A slice never holds two wormholes of the same kind.

The bot does not assign positions within a slice. Players place their own tiles.
