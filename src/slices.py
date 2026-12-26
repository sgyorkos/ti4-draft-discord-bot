"""Map slices for the slice draft.

Tile data is for the Base Game, Prophecy of Kings and (optionally) Thunder's
Edge system tiles, taken from
https://twilight-imperium.fandom.com/wiki/Tiles_List
"""

import random
from typing import NamedTuple

BLUE_PER_SLICE = 3
RED_PER_SLICE = 2


class Tile(NamedTuple):
    planets: tuple = ()  # (name, resources, influence)
    anomaly: str | None = None
    wormhole: str | None = None


# Planet systems
BLUE_TILES = {
    19: Tile((("Wellon", 1, 2),)),
    20: Tile((("Vefut II", 2, 2),)),
    21: Tile((("Thibah", 1, 1),)),
    22: Tile((("Tar'Mann", 1, 1),)),
    23: Tile((("Saudor", 2, 2),)),
    24: Tile((("Mehar Xull", 1, 3),)),
    25: Tile((("Quann", 2, 1),), None, "Beta"),
    26: Tile((("Lodor", 3, 1),), None, "Alpha"),
    27: Tile((("New Albion", 1, 1), ("Starpoint", 3, 1))),
    28: Tile((("Tequ'ran", 2, 0), ("Torkan", 0, 3))),
    29: Tile((("Qucen'n", 1, 2), ("Rarron", 0, 3))),
    30: Tile((("Mellon", 0, 2), ("Zohbat", 3, 1))),
    31: Tile((("Lazar", 1, 0), ("Sakulag", 2, 1))),
    32: Tile((("Dal Bootha", 0, 2), ("Xxehan", 1, 1))),
    33: Tile((("Coorneeq", 1, 2), ("Resculon", 2, 0))),
    34: Tile((("Centauri", 1, 3), ("Gral", 1, 1))),
    35: Tile((("Bereg", 3, 1), ("Lirta IV", 2, 3))),
    36: Tile((("Arnor", 1, 2), ("Lor", 2, 1))),
    37: Tile((("Arinam", 1, 2), ("Meer", 0, 4))),
    38: Tile((("Abyz", 3, 0), ("Fria", 2, 0))),
    59: Tile((("Archon Vail", 1, 3),)),
    60: Tile((("Perimeter", 2, 1),)),
    61: Tile((("Ang", 2, 0),)),
    62: Tile((("Sem-Lore", 3, 2),)),
    63: Tile((("Vorhal", 0, 2),)),
    64: Tile((("Atlas", 3, 1),), None, "Beta"),
    65: Tile((("Primor", 2, 1),)),
    66: Tile((("Hope's End", 3, 0),)),
    69: Tile((("Accoen", 2, 3), ("Jeol Ir", 2, 3))),
    70: Tile((("Kraag", 2, 1), ("Siig", 0, 2))),
    71: Tile((("Bakal", 3, 2), ("Alio Prima", 1, 1))),
    72: Tile((("Lisis", 2, 2), ("Velnor", 2, 1))),
    73: Tile((("Cealdri", 0, 2), ("Xanhact", 0, 1))),
    74: Tile((("Vega Major", 2, 1), ("Vega Minor", 1, 2))),
    75: Tile((("Abaddon", 1, 0), ("Loki", 1, 2), ("Ashtroth", 2, 0))),
    76: Tile((("Rigel I", 0, 1), ("Rigel II", 1, 2), ("Rigel III", 1, 1))),
}

# Anomalies, wormholes and empty space
RED_TILES = {
    39: Tile((), None, "Alpha"),
    40: Tile((), None, "Beta"),
    41: Tile((), "Gravity Rift", None),
    42: Tile((), "Nebula", None),
    43: Tile((), "Supernova", None),
    44: Tile((), "Asteroid Field", None),
    45: Tile((), "Asteroid Field", None),
    46: Tile(),
    47: Tile(),
    48: Tile(),
    49: Tile(),
    50: Tile(),
    67: Tile((("Cormund", 2, 0),), "Gravity Rift", None),
    68: Tile((("Everra", 3, 1),), "Nebula", None),
    77: Tile(),
    78: Tile(),
    79: Tile((), "Asteroid Field", "Alpha"),
    80: Tile((), "Supernova", None),
}

# Thunder's Edge, only dealt when the draft asks for it
TE_BLUE_TILES = {
    97: Tile((("Faunus", 1, 3),)),
    98: Tile((("Garbozia", 2, 1),)),
    99: Tile((("Emelpar", 0, 2),)),
    100: Tile((("Tempesta", 1, 1),)),
    101: Tile((("Olergodt", 2, 1),)),
    102: Tile((("Andeara", 1, 1),), None, "Alpha"),
    103: Tile((("Vira-Pics III", 2, 3),)),
    104: Tile((("Lesab", 2, 1),)),
    105: Tile((("New Terra", 1, 1), ("Tinnes", 2, 1))),
    106: Tile((("Cresius", 0, 1), ("Lazul Rex", 2, 2))),
    107: Tile((("Tiamat", 2, 1), ("Hercalor", 1, 0))),
    108: Tile((("Kostboth", 0, 1), ("Capha", 3, 0))),
    109: Tile((("Bellatrix", 1, 2), ("Tsion Station (space station)", 1, 1))),
    110: Tile((("Horizon", 1, 2), ("Elnath", 2, 0), ("Luthien VI", 3, 1))),
    111: Tile((("Tarana", 1, 2), ("Oluz Station (space station)", 1, 1))),
}

TE_RED_TILES = {
    113: Tile((), "Gravity Rift", "Beta"),
    114: Tile((), "Entropic Scar", None),
    115: Tile((("Industrex", 2, 0),), "Asteroid Field", None),
    116: Tile((("Lemox", 0, 3),), "Entropic Scar", None),
    117: Tile(
        (("The Watchtower (space station)", 1, 1),),
        "Gravity Rift and Asteroid Field",
        None,
    ),
}

ALL_TILES = BLUE_TILES | RED_TILES | TE_BLUE_TILES | TE_RED_TILES
MAX_SLICES = min(len(BLUE_TILES) // BLUE_PER_SLICE, len(RED_TILES) // RED_PER_SLICE)


def optimal_value(slice_tiles):
    """Total value when each planet is spent for its higher number."""
    return sum(
        max(resources, influence)
        for number in slice_tiles
        for _, resources, influence in ALL_TILES[number].planets
    )


def has_duplicate_wormhole(slice_tiles):
    wormholes = [w for n in slice_tiles if (w := ALL_TILES[n].wormhole)]
    return len(wormholes) != len(set(wormholes))


def generate_slices(count, thunders_edge=False, attempts=2000):
    """Deal `count` slices with no shared tiles, as evenly valued as possible.

    Makes many random deals and keeps the one with the smallest gap between the
    strongest and weakest slice.
    """
    if not 1 <= count <= MAX_SLICES:
        raise ValueError(f"Can only make 1 to {MAX_SLICES} slices")

    blue_pool = list(BLUE_TILES | TE_BLUE_TILES if thunders_edge else BLUE_TILES)
    red_pool = list(RED_TILES | TE_RED_TILES if thunders_edge else RED_TILES)

    best, best_gap = None, None
    for _ in range(attempts):
        blue = random.sample(blue_pool, count * BLUE_PER_SLICE)
        red = random.sample(red_pool, count * RED_PER_SLICE)
        slices = [
            blue[i * BLUE_PER_SLICE : (i + 1) * BLUE_PER_SLICE]
            + red[i * RED_PER_SLICE : (i + 1) * RED_PER_SLICE]
            for i in range(count)
        ]
        if any(has_duplicate_wormhole(s) for s in slices):
            continue
        values = [optimal_value(s) for s in slices]
        gap = max(values) - min(values)
        if best_gap is None or gap < best_gap:
            best, best_gap = slices, gap
    if best is None:
        raise RuntimeError("Could not deal valid slices")
    return best


def describe_tile(number):
    tile = ALL_TILES[number]
    parts = [
        f"{name} {resources}/{influence}" for name, resources, influence in tile.planets
    ]
    if tile.anomaly:
        parts.append(tile.anomaly)
    if tile.wormhole:
        parts.append(f"{tile.wormhole} wormhole")
    return f"#{number}: " + (", ".join(parts) or "Empty space")


def describe_slice(index, slice_tiles):
    planets = [p for n in slice_tiles for p in ALL_TILES[n].planets]
    resources = sum(p[1] for p in planets)
    influence = sum(p[2] for p in planets)
    header = (
        f"**Slice {index}** ({resources} resources / {influence} influence, "
        f"optimal value {optimal_value(slice_tiles)})"
    )
    return "\n".join([header] + [describe_tile(n) for n in slice_tiles])
