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
