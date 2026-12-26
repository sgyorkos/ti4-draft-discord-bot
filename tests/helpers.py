from draft import Draft

CHANNEL = 123


def lobby(count: int) -> Draft:
    draft = Draft(channel_id=CHANNEL)
    for player_id in range(1, count + 1):
        draft.join(player_id)
    return draft


def selecting(count: int = 3) -> Draft:
    draft = lobby(count)
    draft.start()
    return draft


def select_first_two(draft: Draft):
    """Every player picks a selectable faction nobody else has taken."""
    taken = set()
    for player_id in draft.players:
        hand = draft.player_factions[player_id]
        pick = next(f for f in hand if f not in taken)
        taken.add(pick)
        draft.select(player_id, pick, next(f for f in hand if f != pick))


def voting(count: int = 3) -> Draft:
    draft = selecting(count)
    select_first_two(draft)
    return draft


def current_voter(draft: Draft) -> int:
    return draft.draft_order[draft.current_voter]


def current_picker(draft: Draft) -> int:
    return draft.draft_order[draft.current_picker]


def picking(count: int = 3) -> Draft:
    draft = voting(count)
    while draft.phase == 2:
        options = draft.optional_factions - draft.final_factions
        draft.cast_vote(current_voter(draft), min(options))
    return draft


def next_pick(draft: Draft) -> tuple[str, int]:
    """A legal pick for whoever's turn it is."""
    choices = draft.player_choices[current_picker(draft)]
    if choices["faction"] is None:
        taken = {c["faction"] for c in draft.player_choices.values()}
        return "faction", min(draft.final_factions - taken)
    if choices["slice"] is None:
        return "slice", draft.available_slices[0]
    if choices["location"] is None:
        return "location", draft.available_locations[0]
    return "strategy", draft.available_strategies[0]
