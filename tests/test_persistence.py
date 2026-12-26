import json

import pytest
from helpers import (
    CHANNEL,
    current_picker,
    current_voter,
    lobby,
    next_pick,
    picking,
    selecting,
    voting,
)

from draft import Draft, DraftError


def half_picked() -> Draft:
    draft = picking()
    for _ in range(4):  # past the first snake turnaround
        kind, value = next_pick(draft)
        draft.pick(current_picker(draft), kind, str(value))
    return draft


@pytest.mark.parametrize("make", [lobby, selecting, voting, picking])
def test_round_trip(tmp_path, make):
    draft = make(3)
    draft.save(tmp_path)
    assert Draft.load(CHANNEL, tmp_path) == draft


def test_round_trip_keeps_vote_turn(tmp_path):
    draft = voting()
    draft.cast_vote(current_voter(draft), min(draft.optional_factions))
    draft.save(tmp_path)
    loaded = Draft.load(CHANNEL, tmp_path)
    assert loaded == draft
    loaded.cast_vote(current_voter(loaded), min(loaded.optional_factions))


def test_round_trip_keeps_snake_direction(tmp_path):
    draft = half_picked()
    draft.save(tmp_path)
    loaded = Draft.load(CHANNEL, tmp_path)
    assert loaded == draft
    assert loaded.draft_direction == -1
    kind, value = next_pick(loaded)
    loaded.pick(current_picker(loaded), kind, str(value))


def test_missing_save(tmp_path):
    assert Draft.load(CHANNEL, tmp_path) is None


def test_unreadable_save(tmp_path):
    (tmp_path / f"draft_{CHANNEL}.json").write_text("{not json")
    with pytest.raises(DraftError, match="unreadable"):
        Draft.load(CHANNEL, tmp_path)


def test_delete(tmp_path):
    draft = lobby(2)
    draft.save(tmp_path)
    draft.delete(tmp_path)
    draft.delete(tmp_path)  # deleting twice is fine
    assert not Draft.exists(CHANNEL, tmp_path)


def test_save_from_before_slices_still_loads(tmp_path):
    draft = picking()
    draft.save(tmp_path)
    path = Draft.save_path(CHANNEL, tmp_path)
    data = json.loads(path.read_text())
    for key in ("slices", "available_slices", "thunders_edge"):
        del data[key]
    for choices in data["player_choices"].values():
        del choices["slice"]
    data["map_url"] = "https://example.com"
    path.write_text(json.dumps(data))

    loaded = Draft.load(CHANNEL, tmp_path)
    assert loaded.available_slices == [1, 2, 3]
    assert all(c["slice"] is None for c in loaded.player_choices.values())
