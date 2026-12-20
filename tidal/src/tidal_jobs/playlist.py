"""Reading playlists, and noticing when TIDAL sends only part of one."""

import time

import tidalapi

from tidal_jobs.session import JobError


def fetch_tracks(playlist: tidalapi.Playlist, pause_seconds: float = 0) -> list[tidalapi.Track]:
    """Return every track, or raise if the list doesn't match TIDAL's own count."""
    expected = playlist.get_tracks_count()
    tracks: list[tidalapi.Track] = []
    while len(tracks) < expected:
        if tracks:
            time.sleep(pause_seconds)
        page = playlist.tracks(offset=len(tracks))
        if not page:
            break
        tracks.extend(page)
    if len(tracks) != expected:
        raise JobError(f"TIDAL returned {len(tracks)} of {expected} tracks")
    return tracks


def describe(track: tidalapi.Track) -> dict:
    """Return what is worth keeping about a track: enough to find it again.

    A track that TIDAL has removed can come without its artist or album.
    """
    return {
        "name": track.name,
        "artist": track.artist.name if track.artist else None,
        "album": track.album.name if track.album else None,
        "version": track.version,
        "num": track.track_num,
        "id": track.id,
        "artists": [artist.name for artist in track.artists],
        "available": track.available,
    }
