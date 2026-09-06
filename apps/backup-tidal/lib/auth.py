"""Functions for authenticating to Tidal."""

from pathlib import Path
import hashlib
import json
import os
import tidalapi


class TidalAuthError(RuntimeError):
    """Raised when stored Tidal credentials cannot authenticate a session."""


def _atomic_write(path: Path, contents: bytes):
    """Atomically write private file contents."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")

    with open(temporary_path, "wb") as output_f:
        output_f.write(contents)
        output_f.flush()
        os.fsync(output_f.fileno())

    temporary_path.chmod(0o600)
    temporary_path.replace(path)


def seed_creds(seed_path: str, path_to_creds: str) -> bool:
    """Copy changed seed credentials into persistent storage."""
    seed_contents = Path(seed_path).read_bytes()
    json.loads(seed_contents)
    seed_digest = hashlib.sha256(seed_contents).hexdigest()

    creds_path = Path(path_to_creds)
    marker_path = creds_path.with_name(f".{creds_path.name}.seed-sha256")
    marker_digest = marker_path.read_text(encoding="utf-8").strip() if marker_path.exists() else ""

    if creds_path.exists() and creds_path.stat().st_size > 0 and marker_digest == seed_digest:
        return False

    _atomic_write(creds_path, seed_contents)
    _atomic_write(marker_path, f"{seed_digest}\n".encode())
    return True


def store_creds(session: tidalapi.Session, path_to_creds: str):
    """Atomically store Tidal session credentials to a JSON file."""
    creds = {
        "token_type": session.token_type,
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "expiry_time": session.expiry_time,
    }

    _atomic_write(Path(path_to_creds), json.dumps(creds, default=str).encode())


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
