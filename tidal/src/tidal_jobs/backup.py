"""Back up one TIDAL playlist to a Git repository, as JSON."""

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path

from tidal_jobs import session
from tidal_jobs.gitrepo import BackupRepo
from tidal_jobs.playlist import describe, fetch_tracks


@dataclass(frozen=True)
class Config:
    """Which playlist to back up, and what to call its file."""

    playlist_id: str
    playlist_name: str

    @classmethod
    def load(cls, path: Path) -> "Config":
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            config = cls(playlist_id=raw["playlist_id"], playlist_name=raw["playlist_name"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise session.JobError(f"Can't read the config ({type(error).__name__})") from None
        if not config.playlist_name or Path(config.filename).name != config.filename:
            raise session.JobError("playlist_name must be a plain file name")
        return config

    @property
    def filename(self) -> str:
        return f"{self.playlist_name}.json"


def backup(output: Path | None = None) -> None:
    """Fetch the playlist, then push it, or write it to `output` instead."""
    config = Config.load(Path(session.require_env("PATH_TO_CONFIG")))
    credentials = Path(session.require_env("PATH_TO_CREDS"))
    repo = None if output else BackupRepo.from_env()
    pause = float(os.environ.get("RATE_LIMIT_SLEEP_SECONDS", "8"))

    tidal = session.sign_in(credentials)
    tracks = fetch_tracks(tidal.playlist(config.playlist_id), pause)
    content = json.dumps([describe(track) for track in tracks], default=str, indent=2)
    summary = f"{config.playlist_name}: {len(tracks)} tracks"

    if repo is None:
        (output / config.filename).write_text(content, encoding="utf-8")
        print(f"Wrote {summary} to {output}; nothing was pushed")
    elif repo.save(config.filename, content, summary):
        print(f"Backed up {summary}")
    else:
        print(f"No changes in {summary}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        metavar="DIR",
        help="write the file to this folder and don't touch Git",
    )
    args = parser.parse_args()
    session.run(lambda: backup(args.output))


if __name__ == "__main__":
    main()
