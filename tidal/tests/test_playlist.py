import pytest

from tests.fakes import Playlist, track
from tidal_jobs.playlist import describe, fetch_tracks
from tidal_jobs.session import JobError


def test_fetches_every_page_in_order():
    assert [t.id for t in fetch_tracks(Playlist("12345"))] == [1, 2, 3, 4, 5]


def test_an_empty_playlist_is_not_an_error():
    assert fetch_tracks(Playlist("")) == []


@pytest.mark.parametrize("count", [2, 4])
def test_refuses_a_list_that_does_not_match_the_count(count):
    with pytest.raises(JobError, match=f"3 of {count} tracks"):
        fetch_tracks(Playlist("123", page_size=3, count=count))


def test_pauses_between_pages_only(monkeypatch):
    pauses = []
    monkeypatch.setattr("time.sleep", pauses.append)
    fetch_tracks(Playlist("12345"), pause_seconds=8)
    assert pauses == [8, 8]


def test_describe_keeps_the_file_format():
    assert describe(track(7)) == {
        "name": "Song",
        "artist": "Band",
        "album": "Album",
        "version": None,
        "num": 1,
        "id": 7,
        "artists": ["Band"],
        "available": True,
    }


def test_describe_copes_with_a_removed_track():
    removed = track(7)
    removed.artist = removed.album = None
    removed.artists = []
    described = describe(removed)
    assert (described["artist"], described["album"], described["artists"]) == (None, None, [])
