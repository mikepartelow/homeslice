from types import SimpleNamespace

import pytest
from tidalapi.mix import MixType

from tests.fakes import Playlist, track
from tidal_jobs.discovery import discovery_tracks, sync
from tidal_jobs.session import JobError


def account(*mixes):
    return SimpleNamespace(mixes=lambda: SimpleNamespace(categories=[SimpleNamespace(items=mixes)]))


def mix(size, mix_id="a", mix_type=MixType.discovery):
    return SimpleNamespace(
        id=mix_id, mix_type=mix_type, items=lambda: [track(i) for i in range(size)]
    )


def test_finds_the_discovery_mix_among_others():
    tidal = account(mix(3, "other", MixType.artist), mix(10))
    assert discovery_tracks(tidal) == [str(i) for i in range(10)]


@pytest.mark.parametrize("mixes", [[], [mix(10, "a"), mix(10, "b")], [mix(9)], [mix(0)]])
def test_refuses_a_missing_ambiguous_or_partial_mix(mixes):
    with pytest.raises(JobError):
        discovery_tracks(account(*mixes))


@pytest.mark.parametrize("before", ["", "12", "4", "124"])
def test_replaces_the_contents(before):
    playlist = Playlist(before)
    assert sync(playlist, ["4", "5"])
    assert playlist.ids == ["4", "5"]


def test_leaves_a_matching_playlist_alone():
    assert not sync(Playlist("45", lose_added=99), ["4", "5"])


def test_keeps_the_old_tracks_when_adding_fails():
    playlist = Playlist("12", lose_added=1)
    with pytest.raises(JobError, match="old ones were kept"):
        sync(playlist, ["4", "5"])
    assert playlist.ids[:2] == ["1", "2"]


def test_the_next_run_recovers_when_removing_fails():
    playlist = Playlist("12", remove_works=False)
    with pytest.raises(JobError):
        sync(playlist, ["4", "5"])
    playlist.remove_works = True
    assert sync(playlist, ["4", "5"])
    assert playlist.ids == ["4", "5"]


def test_never_empties_the_playlist():
    playlist = Playlist("12")
    with pytest.raises(JobError):
        sync(playlist, [])
    assert playlist.ids == ["1", "2"]


def test_refuses_a_playlist_with_videos():
    playlist = Playlist("12")
    playlist.num_videos = 1
    with pytest.raises(JobError, match="videos"):
        sync(playlist, ["4"])
