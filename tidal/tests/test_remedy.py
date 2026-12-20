from types import SimpleNamespace

from tests.fakes import track
from tidal_jobs.remedy import find_replacement, remedy


def missing(**changes):
    wanted = {"id": 1, "name": "Song", "artist": "Band", "album": "Album", "available": False}
    return {**wanted, **changes}


def account(*results):
    added, created = [], []
    playlist = SimpleNamespace(add=added.append)
    user = SimpleNamespace(create_playlist=lambda *args: created.append(args) or playlist)
    tidal = SimpleNamespace(search=lambda query, models: {"tracks": results}, user=user)
    return tidal, added, created


def test_prefers_the_same_artist_and_album():
    tidal, *_ = account(
        track(2, artist="Cover Band"), track(3, album="Hits"), track(4, album="Album (Remastered)")
    )
    assert find_replacement(tidal, missing()) == 4


def test_ignores_other_songs_and_the_missing_track_itself():
    tidal, *_ = account(track(1), track(2, name="Another"))
    assert find_replacement(tidal, missing()) is None


def test_one_miss_does_not_stop_the_rest():
    tidal, added, created = account(track(2, name="Findable"))
    tracks = [missing(name="Gone"), missing(name="Findable"), missing(available=True)]
    assert remedy(tidal, tracks, "fixed") == 1
    assert added == [["2"]]
    assert len(created) == 1


def test_finding_nothing_creates_no_playlist():
    tidal, _, created = account()
    assert remedy(tidal, [missing()], "fixed") == 0
    assert created == []
