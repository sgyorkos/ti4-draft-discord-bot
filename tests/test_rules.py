import pytest
from helpers import current_picker, lobby, next_pick, picking, selecting

from draft import DraftError


@pytest.mark.parametrize("count", range(2, 9))
def test_snake_order(count):
    draft = picking(count)
    order = draft.draft_order
    turns = []
    while not draft.is_complete:
        turns.append(current_picker(draft))
        kind, value = next_pick(draft)
        draft.pick(current_picker(draft), kind, str(value))
    assert turns == order + order[::-1] + order


def test_need_two_players():
    with pytest.raises(DraftError, match="at least 2"):
        lobby(1).start()


def test_select_requires_factions_from_hand():
    draft = selecting()
    hand = draft.player_factions[1]
    other = next(f for f in range(1, 26) if f not in hand)
    with pytest.raises(DraftError, match="assigned factions"):
        draft.select(1, hand[0], other)


def test_pick_rejects_wrong_turn():
    draft = picking()
    waiting = draft.draft_order[1]
    with pytest.raises(DraftError, match="not your turn"):
        draft.pick(waiting, "location", "1")


def test_cannot_pick_a_taken_faction():
    draft = picking()
    faction = min(draft.final_factions)
    draft.pick(current_picker(draft), "faction", str(faction))
    with pytest.raises(DraftError, match="already been taken"):
        draft.pick(current_picker(draft), "faction", str(faction))


def test_selected_faction_leaves_optional_pool():
    """One player's optional faction is another's selection: it used to softlock."""
    draft = lobby(2)
    draft.start()
    draft.player_factions = {1: [1, 2, 3, 4], 2: [1, 5, 6, 7]}
    draft.select(1, 2, 1)
    draft.select(2, 1, 5)
    assert draft.optional_factions == {5}


def test_skips_voting_when_nothing_is_optional():
    draft = lobby(2)
    draft.start()
    draft.player_factions = {1: [1, 2, 3, 4], 2: [1, 2, 6, 7]}
    draft.select(1, 1, 2)
    draft.select(2, 2, 1)
    assert draft.phase == 3


def test_cannot_select_another_players_faction():
    draft = lobby(2)
    draft.start()
    draft.player_factions = {1: [1, 2, 3, 4], 2: [1, 5, 6, 7]}
    draft.select(1, 1, 2)
    with pytest.raises(DraftError, match="already selectable"):
        draft.select(2, 1, 5)


def test_cannot_restart():
    draft = selecting()
    with pytest.raises(DraftError, match="already started"):
        draft.start()


def test_late_join_says_draft_started():
    draft = selecting()
    with pytest.raises(DraftError, match="already started"):
        draft.join(1)


def test_player_cap():
    draft = lobby(8)
    with pytest.raises(DraftError, match="full"):
        draft.join(9)


@pytest.mark.parametrize("count", range(2, 9))
@pytest.mark.parametrize("pool_size", [17, 25])
def test_every_player_gets_an_exclusive_faction(count, pool_size):
    """Without one, a player could be left with nothing they can select."""
    for _ in range(50):
        draft = lobby(count)
        draft.start(pool=range(1, pool_size + 1))
        hands = list(draft.player_factions.values())
        for position, hand in enumerate(hands):
            others = {f for i, h in enumerate(hands) if i != position for f in h}
            assert len(set(hand)) == 4
            assert set(hand) - others
        if count * 4 <= pool_size:
            assert len({f for hand in hands for f in hand}) == count * 4
