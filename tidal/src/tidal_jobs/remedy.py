"""Find replacements for a backup's unavailable tracks, and put them in a playlist.

TIDAL sometimes drops a track and offers the same recording under another ID.
This searches for each missing track by name and artist.
"""

import argparse
import json
from pathlib import Path

import tidalapi

from tidal_jobs import session

BATCH_SIZE = 100


def simplify(album: str) -> str:
    return album.replace(" (Remastered)", "")


def score(candidate: tidalapi.Track, wanted: dict) -> int:
    """Rate a search result. Zero means it's a different song."""
    if candidate.name != wanted["name"]:
        return 0
    same_artist = candidate.artist.name == wanted["artist"]
    same_album = simplify(candidate.album.name) == simplify(wanted["album"] or "")
    return 1 + same_artist + same_album


def find_replacement(tidal: tidalapi.Session, wanted: dict) -> int | None:
    """Return the ID of the best match, or None."""
    best, best_score = None, 0
    for query in (f"{wanted['artist'] or ''} {wanted['name']}".strip(), wanted["name"]):
        for candidate in tidal.search(query, models=[tidalapi.Track])["tracks"]:
            rating = score(candidate, wanted)
            if rating > best_score and candidate.id != wanted["id"]:
                best, best_score = candidate.id, rating
    return best


def remedy(tidal: tidalapi.Session, tracks: list[dict], playlist_name: str) -> int:
    """Create a playlist of replacements. Return how many were found."""
    found = []
    for track in tracks:
        if track["available"]:
            continue
        replacement = find_replacement(tidal, track)
        print(f"{'Found' if replacement else 'No match for'}: {track['artist']}, {track['name']}")
        if replacement:
            found.append(str(replacement))
    if found:
        playlist = tidal.user.create_playlist(playlist_name, "Replacements for unavailable tracks")
        for start in range(0, len(found), BATCH_SIZE):
            playlist.add(found[start : start + BATCH_SIZE])
    return len(found)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path, help="a playlist saved by backup-tidal")
    parser.add_argument("name", help="name of the playlist to create")
    args = parser.parse_args()

    def job() -> None:
        tracks = json.loads(args.backup.read_text(encoding="utf-8"))
        tidal = session.sign_in(Path(session.require_env("PATH_TO_CREDS")))
        print(f"Added {remedy(tidal, tracks, args.name)} tracks to {args.name}")

    session.run(job)


if __name__ == "__main__":
    main()
