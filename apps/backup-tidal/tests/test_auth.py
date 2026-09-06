"""Tests for Tidal credential loading and persistence."""

import json
from pathlib import Path
import tempfile
import unittest

from lib import auth


class FakeSession:
    """Minimal tidalapi session double for authentication tests."""

    token_type = "Bearer"
    access_token = "refreshed-access"
    refresh_token = "refreshed-refresh"
    expiry_time = "2099-01-01T00:00:00Z"

    def __init__(self, logged_in: bool = True):
        self.logged_in = logged_in

    def load_oauth_session(self, *_args):
        """Accept stored credentials without contacting Tidal."""

    def check_login(self) -> bool:
        """Return the configured login result."""
        return self.logged_in


class FakeResponse:
    """Successful token-refresh response."""

    ok = True
    status_code = 200

    def __init__(self, refresh_token=None):
        self.refresh_token = refresh_token

    def json(self):
        payload = {
            "access_token": "new-access",
            "expires_in": 3600,
            "token_type": "Bearer",
        }
        if self.refresh_token is not None:
            payload["refresh_token"] = self.refresh_token
        return payload


class FakeRequestSession:
    """HTTP session double for token refreshes."""

    def __init__(self, response):
        self.response = response

    def post(self, *_args):
        return self.response


class AuthTest(unittest.TestCase):
    """Validate auth failure handling and refreshed credential persistence."""

    def test_changed_seed_replaces_credentials_without_undoing_refreshes(self):
        with tempfile.TemporaryDirectory() as directory:
            seed_path = Path(directory) / "seed.json"
            creds_path = Path(directory) / "tidal-creds.json"
            first_seed = {"refresh_token": "first-seed"}
            second_seed = {"refresh_token": "second-seed"}

            seed_path.write_text(json.dumps(first_seed), encoding="utf-8")
            self.assertTrue(auth.seed_creds(str(seed_path), str(creds_path)))
            self.assertEqual(json.loads(creds_path.read_text()), first_seed)

            creds_path.write_text(
                json.dumps({"refresh_token": "automatically-refreshed"}),
                encoding="utf-8",
            )
            self.assertFalse(auth.seed_creds(str(seed_path), str(creds_path)))
            self.assertEqual(
                json.loads(creds_path.read_text()),
                {"refresh_token": "automatically-refreshed"},
            )

            seed_path.write_text(json.dumps(second_seed), encoding="utf-8")
            self.assertTrue(auth.seed_creds(str(seed_path), str(creds_path)))
            self.assertEqual(json.loads(creds_path.read_text()), second_seed)

    def test_login_persists_refreshed_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            creds_path = Path(directory) / "tidal-creds.json"
            creds_path.write_text(
                json.dumps(
                    {
                        "token_type": "Bearer",
                        "access_token": "old-access",
                        "refresh_token": "old-refresh",
                        "expiry_time": "2000-01-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )

            auth.login(FakeSession(), str(creds_path))

            stored = json.loads(creds_path.read_text(encoding="utf-8"))
            self.assertEqual(stored["access_token"], "refreshed-access")
            self.assertEqual(stored["refresh_token"], "refreshed-refresh")
            self.assertEqual(creds_path.stat().st_mode & 0o777, 0o600)

    def test_login_rejects_invalid_session(self):
        with tempfile.TemporaryDirectory() as directory:
            creds_path = Path(directory) / "tidal-creds.json"
            creds_path.write_text(
                json.dumps(
                    {
                        "token_type": "Bearer",
                        "access_token": "old-access",
                        "refresh_token": "old-refresh",
                        "expiry_time": "2000-01-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(auth.TidalAuthError, "expired"):
                auth.login(FakeSession(logged_in=False), str(creds_path))

    def test_token_refresh_uses_rotated_refresh_token(self):
        session = auth.PersistentSession()
        session.request_session = FakeRequestSession(FakeResponse("rotated-refresh"))

        self.assertTrue(session.token_refresh("old-refresh"))
        self.assertEqual(session.refresh_token, "rotated-refresh")

    def test_token_refresh_keeps_refresh_token_when_response_omits_one(self):
        session = auth.PersistentSession()
        session.request_session = FakeRequestSession(FakeResponse())

        self.assertTrue(session.token_refresh("old-refresh"))
        self.assertEqual(session.refresh_token, "old-refresh")


if __name__ == "__main__":
    unittest.main()
