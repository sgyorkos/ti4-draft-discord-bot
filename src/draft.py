"""Draft rules and state. Nothing in here talks to Discord."""

import itertools
import json
import os
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

from slices import generate_slices

# Faction numbers come from this order, so only ever add to the end
FACTION_SETS = {
    "base": [
        "The Arborec",
        "The Barony of Letnev",
        "The Clan of Saar",
        "The Embers of Muaat",
        "The Emirates of Hacan",
        "The Federation of Sol",
        "The Ghosts of Creuss",
        "The L1Z1X Mindnet",
        "The Mentak Coalition",
        "The Naalu Collective",
        "The Nekro Virus",
        "The Sardakk N'orr",
        "The Universities of Jol-Nar",
        "The Winnu",
        "The Xxcha Kingdom",
        "The Yin Brotherhood",
        "The Yssaril Tribes",
    ],
    "prophecy_of_kings": [
        "The Argent Flight",
        "The Empyrean",
        "The Mahact Gene-Sorcerers",
        "The Naaz-Rokha Alliance",
        "The Nomad",
        "The Titans of Ul",
        "The Vuil'Raith Cabal",
    ],
    "keleres": [
        "The Council Keleres",
    ],
    "thunders_edge": [
        "Last Bastion",
        "The Ral Nel Consortium",
        "The Deepwrought Scholarate",
        "The Crimson Rebellion",
        "The Firmament / The Obsidian",
    ],
}
TI4_FACTIONS = [name for names in FACTION_SETS.values() for name in names]

FACTION_INDEX = {i + 1: name for i, name in enumerate(TI4_FACTIONS)}

MAX_PLAYERS = 8
HAND_SIZE = 4
SELECTION_TYPES = ("faction", "slice", "location", "strategy")
SAVE_VERSION = 1
# Fields keyed by int, which JSON turns into strings
INT_KEYED = ("player_factions", "selected_factions", "player_choices", "votes")


class DraftError(Exception):
    """A rule violation. The message is shown to the user."""


def faction_pool(setting: str | None = None) -> list[int]:
    """Faction numbers for a comma-separated list of sets; all sets if empty.

    The base game is always included.
    """
    wanted = {name.strip().lower() for name in (setting or "").split(",")} - {""}
    unknown = wanted - FACTION_SETS.keys()
    if unknown:
        raise ValueError(
            f"Unknown faction set(s): {', '.join(sorted(unknown))}. "
            f"Choose from: {', '.join(FACTION_SETS)}"
        )
    if not wanted:
        wanted = set(FACTION_SETS)
    wanted.add("base")
    names = {name for key in wanted for name in FACTION_SETS[key]}
    return [index for index, name in FACTION_INDEX.items() if name in names]


def faction_label(index: int) -> str:
    return f"{index}: {FACTION_INDEX[index]}"


@dataclass
class Draft:
    channel_id: int
    players: list = field(default_factory=list)
    # 0 lobby, 1 initial selection, 2 voting, 3 snake draft
    phase: int = 0
    player_factions: dict = field(default_factory=dict)  # player_id -> hand
    selected_factions: dict = field(default_factory=dict)  # id -> [pick, optional]
    optional_factions: set = field(default_factory=set)
    votes: dict = field(default_factory=dict)  # faction -> set of player_ids
    final_factions: set = field(default_factory=set)
    draft_order: list = field(default_factory=list)
    current_voter: int = 0
    current_picker: int = 0
    draft_round: int = 1
    player_choices: dict = field(default_factory=dict)  # id -> {type: value}
    available_locations: list = field(default_factory=list)
    available_strategies: list = field(default_factory=list)
    draft_direction: int = 1
    creator_id: int | None = None
    slices: list = field(default_factory=list)  # tile numbers for each slice
    available_slices: list = field(default_factory=list)  # slice numbers left
    thunders_edge: bool = False  # deal Thunder's Edge tiles too

    # -- lobby -----------------------------------------------------------

    def join(self, player_id: int):
        if self.phase != 0:
            raise DraftError("The draft has already started! You can't join now.")
        if player_id in self.players:
            raise DraftError("You've already joined this draft!")
        if len(self.players) >= MAX_PLAYERS:
            raise DraftError(f"This draft is full ({MAX_PLAYERS} players).")
        self.players.append(player_id)
        self.player_choices[player_id] = dict.fromkeys(SELECTION_TYPES)

    def leave(self, player_id: int):
        if self.phase != 0:
            raise DraftError("The draft has already started! You can't leave now.")
        self.require_player(player_id)
        self.players.remove(player_id)
        del self.player_choices[player_id]

    def start(self, pool=None, thunders_edge: bool = False):
        """Deal hands from `pool`, a collection of faction indices."""
        if self.phase != 0:
            raise DraftError("The draft has already started!")
        if len(self.players) < 2:
            raise DraftError("Need at least 2 players to start drafting!")
        self.phase = 1
        self.thunders_edge = thunders_edge
        count = len(self.players)
        self.available_locations = list(range(1, count + 1))
        self.available_strategies = list(range(1, count + 1))
        self.deal_slices()
        self._deal(FACTION_INDEX if pool is None else pool)

    def deal_slices(self):
        """Make one map slice per player."""
        count = len(self.players)
        self.slices = generate_slices(count, self.thunders_edge)
        self.available_slices = list(range(1, count + 1))

    def _deal(self, pool):
        """Give each player 4 factions, at least one of which is theirs alone."""
        pool = list(pool)
        random.shuffle(pool)
        count = len(self.players)
        if count * HAND_SIZE <= len(pool):
            hands = [
                list(hand) for hand in itertools.batched(pool, HAND_SIZE, strict=False)
            ]
        else:
            # One exclusive faction each, then go around the rest repeatedly
            shared = itertools.cycle(pool[count:])
            hands = [
                [own, *itertools.islice(shared, HAND_SIZE - 1)] for own in pool[:count]
            ]
        self.player_factions = dict(zip(self.players, hands, strict=False))

    # -- phase 1: selection ----------------------------------------------

    def select(self, player_id: int, faction: int, optional: int):
        if self.phase != 1:
            raise DraftError("This command is only available in Phase 1!")
        self.require_player(player_id)
        if player_id in self.selected_factions:
            raise DraftError("You've already made your selection!")
        hand = self.player_factions[player_id]
        if faction not in hand or optional not in hand:
            raise DraftError("Both factions must be from your assigned factions!")
        if faction == optional:
            raise DraftError("You must select two different factions!")
        if any(faction == taken for taken, _ in self.selected_factions.values()):
            raise DraftError(
                "That faction is already selectable. Choose a different one."
            )

        self.selected_factions[player_id] = [faction, optional]
        self.final_factions.add(faction)
        self.optional_factions.add(optional)

        if len(self.selected_factions) == len(self.players):
            # Anything someone made selectable no longer needs votes
            self.optional_factions -= self.final_factions
            self.draft_order = self.players.copy()
            random.shuffle(self.draft_order)
            self.phase = 2 if self.optional_factions else 3

    # -- phase 2: voting --------------------------------------------------

    def cast_vote(self, player_id: int, faction: int) -> bool:
        """Record a vote. Returns True if it voted the faction in."""
        if self.phase != 2:
            raise DraftError("This command is only available in Phase 2!")
        self.require_player(player_id)
        if player_id != self.draft_order[self.current_voter]:
            raise DraftError(
                "It's not your turn to vote! It's "
                f"<@{self.draft_order[self.current_voter]}>'s turn."
            )
        if faction not in self.optional_factions:
            raise DraftError("This faction is not in the optional pool!")

        self.votes.setdefault(faction, set()).add(player_id)
        voted_in = len(self.votes[faction]) >= 2
        if voted_in:
            self.final_factions.add(faction)
            self.optional_factions.remove(faction)

        self.current_voter = (self.current_voter + 1) % len(self.draft_order)
        all_voted = all(
            any(voter in votes for votes in self.votes.values())
            for voter in self.draft_order
        )
        if not self.optional_factions or all_voted:
            self.phase = 3
        return voted_in

    # -- phase 3: snake draft --------------------------------------------

    def pick(self, player_id: int, selection_type: str, value: str) -> int:
        """Make one snake-draft pick. Returns the numeric value picked."""
        if self.phase != 3:
            raise DraftError("This command is only available in Phase 3!")
        self.require_player(player_id)
        if player_id != self.draft_order[self.current_picker]:
            raise DraftError("It's not your turn to pick!")
        selection_type = selection_type.lower()
        if selection_type not in SELECTION_TYPES:
            raise DraftError(
                "Invalid selection type! Choose from: " + ", ".join(SELECTION_TYPES)
            )
        if self.player_choices[player_id][selection_type] is not None:
            raise DraftError(f"You've already selected your {selection_type}!")
        try:
            number = int(value)
        except ValueError:
            raise DraftError(f"{selection_type.title()} must be a number!") from None

        if selection_type == "faction":
            if number not in self.final_factions:
                raise DraftError(
                    "Invalid faction! Choose from the available factions (by index)."
                )
            if any(number == c["faction"] for c in self.player_choices.values()):
                raise DraftError("That faction has already been taken!")
        else:
            pool = {
                "slice": self.available_slices,
                "location": self.available_locations,
                "strategy": self.available_strategies,
            }[selection_type]
            if number not in pool:
                raise DraftError(f"Invalid {selection_type}! Choose an available one.")
            pool.remove(number)

        self.player_choices[player_id][selection_type] = number
        self._advance_picker()
        return number

    def _advance_picker(self):
        self.current_picker += self.draft_direction
        if not 0 <= self.current_picker < len(self.draft_order):
            # End of round: reverse direction
            self.draft_direction *= -1
            if self.draft_direction == 1:
                self.draft_round += 1
                self.current_picker = 0
            else:
                self.current_picker = len(self.draft_order) - 1

    @property
    def is_complete(self) -> bool:
        return bool(self.player_choices) and all(
            value is not None
            for choices in self.player_choices.values()
            for value in choices.values()
        )

    def require_player(self, player_id: int):
        if player_id not in self.players:
            raise DraftError("You're not part of this draft!")

    # -- persistence ------------------------------------------------------

    @staticmethod
    def save_path(channel_id: int, data_dir) -> Path:
        return Path(data_dir) / f"draft_{channel_id}.json"

    @classmethod
    def exists(cls, channel_id: int, data_dir) -> bool:
        return cls.save_path(channel_id, data_dir).exists()

    def save(self, data_dir):
        path = self.save_path(self.channel_id, data_dir)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": SAVE_VERSION, **asdict(self)}
        # Write then rename, so a crash can't leave a half-written save
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=4, default=sorted))
        os.replace(temporary, path)

    @classmethod
    def load(cls, channel_id: int, data_dir):
        """Return the saved draft, or None if there isn't one."""
        try:
            data = json.loads(cls.save_path(channel_id, data_dir).read_text())
            if data.pop("version") != SAVE_VERSION:
                raise ValueError("unknown save version")
            for name in INT_KEYED:
                data[name] = {int(key): value for key, value in data[name].items()}
            data["votes"] = {key: set(value) for key, value in data["votes"].items()}
            data["optional_factions"] = set(data["optional_factions"])
            data["final_factions"] = set(data["final_factions"])
            # Saves made before the slice draft have a map link and no slices
            data.pop("map_url", None)
            draft = cls(**data)
            for choices in draft.player_choices.values():
                choices.setdefault("slice", None)
            if draft.phase > 0 and not draft.slices:
                draft.deal_slices()
            return draft
        except FileNotFoundError:
            return None
        except (AttributeError, KeyError, TypeError, ValueError):
            raise DraftError(
                "The saved draft for this channel is unreadable."
            ) from None

    def delete(self, data_dir):
        self.save_path(self.channel_id, data_dir).unlink(missing_ok=True)
