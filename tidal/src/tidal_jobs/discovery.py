"""Copy TIDAL's generated discovery mix into a playlist of your own.

TIDAL replaces the mix every day. The playlist keeps the same address, so it
can be saved, shared or played by name.
"""

import argparse
from pathlib import Path

import tidalapi
from tidalapi.mix import MixType

from tidal_jobs import session
from tidal_jobs.playlist import fetch_tracks

MIX_SIZE = 10


def discovery_tracks(tidal: tidalapi.Session) -> list[str]:
    """Return the IDs of today's discovery mix, and never a partial one."""
    mixes = {
        item.id: item
        for category in tidal.mixes().categories
        for item in getattr(category, "items", [])
        if getattr(item, "mix_type", None) == MixType.discovery
    }
    if len(mixes) != 1:
        raise session.JobError(f"Expected one discovery mix, found {len(mixes)}")
    (mix,) = mixes.values()
    tracks = mix.items()
    if len(tracks) != MIX_SIZE or not all(isinstance(t, tidalapi.Track) for t in tracks):
        raise session.JobError(f"Expected a discovery mix of {MIX_SIZE} tracks")
    return [str(track.id) for track in tracks]


def playlist_tracks(playlist: tidalapi.UserPlaylist) -> list[str]:
    """Return the playlist's track IDs. Videos would shift the positions, so refuse them."""
    if playlist.num_videos:
        raise session.JobError("The destination playlist contains videos")
    return [str(track.id) for track in fetch_tracks(playlist)]


def sync(playlist: tidalapi.UserPlaylist, wanted: list[str]) -> bool:
    """Make the playlist contain exactly the wanted tracks. Return False if it already does.

    New tracks are added before old ones are removed, so a failure part way
    leaves a playlist that still plays. The next run cleans it up.
    """
    if not wanted:
        raise session.JobError("There are no tracks to copy")
    previous = playlist_tracks(playlist)
    if previous == wanted:
        return False
    playlist.add(wanted, allow_duplicates=True)
    if playlist_tracks(playlist) != previous + wanted:
        raise session.JobError("The new tracks weren't all added; the old ones were kept")
    if previous and not playlist.remove_by_indices(range(len(previous))):
        raise session.JobError("The old tracks weren't removed")
    if playlist_tracks(playlist) != wanted:
        raise session.JobError("The playlist doesn't match the mix after the update")
    return True


def copy_mix(dry_run: bool = False) -> None:
    """Copy today's mix into the playlist named by PLAYLIST_ID."""
    playlist_id = session.require_env("PLAYLIST_ID")
    tidal = session.sign_in(Path(session.require_env("PATH_TO_CREDS")))
    playlist = tidal.playlist(playlist_id)
    if not isinstance(playlist, tidalapi.UserPlaylist) or playlist.creator.id != tidal.user.id:
        raise session.JobError("The destination must be a playlist you own")

    wanted = discovery_tracks(tidal)
    if dry_run:
        current = playlist_tracks(playlist)
        state = "already matches" if current == wanted else "would be updated"
        print(f"Dry run: the playlist has {len(current)} tracks and {state}")
    elif sync(playlist, wanted):
        print(f"Copied {len(wanted)} tracks")
    else:
        print("The playlist is already up to date")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="look, but change nothing")
    args = parser.parse_args()
    session.run(lambda: copy_mix(args.dry_run))


if __name__ == "__main__":
    main()
