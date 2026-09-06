"""Functions for authenticating to Tidal."""

from pathlib import Path
import json
import os
import tidalapi


class TidalAuthError(RuntimeError):
    """Raised when stored Tidal credentials cannot authenticate a session."""


def store_creds(session: tidalapi.Session, path_to_creds: str):
    """Atomically store Tidal session credentials to a JSON file."""
    creds = {
        "token_type": session.token_type,
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "expiry_time": session.expiry_time,
    }

    creds_path = Path(path_to_creds)
    creds_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = creds_path.with_name(f".{creds_path.name}.tmp")

    with open(temporary_path, "w", encoding="utf-8") as creds_f:
        json.dump(creds, creds_f, default=str)
        creds_f.flush()
        os.fsync(creds_f.fileno())

    temporary_path.chmod(0o600)
    temporary_path.replace(creds_path)


def load_creds(path_to_creds: str):
    """Load Tidal session credentials from a JSON file."""
    if Path(path_to_creds).exists():
        with open(path_to_creds, "r", encoding="utf-8") as creds_f:
            return json.load(creds_f)
    return None


def login(session: tidalapi.Session, path_to_creds: str):
    """Login to Tidal with stored or fresh credentials."""
    creds = load_creds(path_to_creds)
    if creds is None:
        raise TidalAuthError(
            "Tidal credentials are missing; run `make login` and update the deployment secret."
        )

    try:
        session.load_oauth_session(
            creds["token_type"],
            creds["access_token"],
            creds["refresh_token"],
            creds["expiry_time"],
        )
        if not session.check_login():
            raise TidalAuthError(
                "Tidal credentials are expired; run `make login` and update the deployment secret."
            )
        store_creds(session, path_to_creds)
    except TidalAuthError:
        raise
    except Exception as exc:
        raise TidalAuthError(
            "Tidal authentication failed; run `make login` and update the deployment secret."
        ) from exc
