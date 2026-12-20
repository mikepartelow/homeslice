"""Signing in to TIDAL with stored credentials."""

import datetime
import json
import os
import sys
from functools import partial
from pathlib import Path

import tidalapi

CREDENTIAL_KEYS = ("token_type", "access_token", "refresh_token", "expiry_time")
TIMEOUT_SECONDS = 30


class JobError(RuntimeError):
    """A failure whose message is safe to show in a log."""


def require_env(name: str) -> str:
    """Return a required environment variable."""
    if value := os.environ.get(name):
        return value
    raise JobError(f"{name} is required")


def new_session() -> tidalapi.Session:
    """Return a signed-out session whose requests can't hang forever."""
    session = tidalapi.Session()
    http = session.request_session
    http.request = partial(http.request, timeout=TIMEOUT_SECONDS)
    keep_versions(session)
    return session


def keep_versions(session: tidalapi.Session) -> None:
    """Keep a track's version, such as "Remastered", when TIDAL has dropped the track.

    tidalapi reads it only for available tracks, but it helps most in finding a
    replacement for one that's gone.
    """
    parse_track = session.parse_track

    def parse(raw: dict, *args, **kwargs) -> tidalapi.Track:
        track = parse_track(raw, *args, **kwargs)
        track.version = raw.get("version")
        return track

    session.parse_track = parse


def sign_in(path: Path) -> tidalapi.Session:
    """Sign in with the credentials that `tidal-login` saved.

    The file is only read. tidalapi gets a fresh access token from the refresh
    token when it needs one, and keeps it in memory.
    """
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
        credentials = {key: stored[key] for key in CREDENTIAL_KEYS}
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise JobError(f"Can't read TIDAL credentials ({type(error).__name__})") from None

    session = new_session()
    if not session.load_oauth_session(**credentials) or not session.check_login():
        raise JobError("TIDAL rejected the stored credentials; run tidal-login again")
    return session


def save_credentials(session: tidalapi.Session, path: Path) -> None:
    """Save a signed-in session, readable only by its owner."""
    credentials = {key: getattr(session, key) for key in CREDENTIAL_KEYS}
    if isinstance(credentials["expiry_time"], datetime.datetime):
        credentials["expiry_time"] = credentials["expiry_time"].isoformat()
    path.touch(mode=0o600)
    path.chmod(0o600)
    path.write_text(json.dumps(credentials), encoding="utf-8")


def run(job) -> None:
    """Run a job and exit non-zero if it fails.

    Errors from HTTP libraries can contain URLs and tokens, so only a JobError's
    own text reaches the log. Anything else is reported by type.
    """
    try:
        job()
    except JobError as error:
        sys.exit(f"Failed: {error}")
    except Exception as error:
        sys.exit(f"Failed: unexpected {type(error).__name__}")
