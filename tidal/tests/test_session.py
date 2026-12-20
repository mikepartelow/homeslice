import datetime
import json
from types import SimpleNamespace

import pytest
import tidalapi

from tidal_jobs import session

CREDENTIALS = {
    "token_type": "Bearer",
    "access_token": "secret-a",
    "refresh_token": "secret-r",
    "expiry_time": "2026-01-01 00:00:00",
}


@pytest.fixture
def credentials(tmp_path):
    path = tmp_path / "creds.json"
    path.write_text(json.dumps(CREDENTIALS))
    return path


def test_signs_in_with_the_stored_credentials(credentials, monkeypatch):
    seen = {}
    monkeypatch.setattr(
        tidalapi.Session, "load_oauth_session", lambda self, **kw: bool(seen.update(kw) or True)
    )
    monkeypatch.setattr(tidalapi.Session, "check_login", lambda self: True)
    session.sign_in(credentials)
    assert seen == CREDENTIALS


def test_rejected_credentials_say_what_to_do(credentials, monkeypatch):
    monkeypatch.setattr(tidalapi.Session, "load_oauth_session", lambda self, **kw: False)
    with pytest.raises(session.JobError, match="tidal-login"):
        session.sign_in(credentials)


@pytest.mark.parametrize("content", ["", "{}", "[]", '{"token_type": "Bearer"}'])
def test_unreadable_credentials(tmp_path, content):
    path = tmp_path / "creds.json"
    path.write_text(content)
    with pytest.raises(session.JobError, match="Can't read"):
        session.sign_in(path)


def test_saved_credentials_are_private_and_load_again(tmp_path):
    path = tmp_path / "creds.json"
    expiry = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    session.save_credentials(SimpleNamespace(**{**CREDENTIALS, "expiry_time": expiry}), path)
    assert path.stat().st_mode & 0o777 == 0o600
    assert json.loads(path.read_text())["expiry_time"] == "2026-01-01T00:00:00+00:00"


def test_unexpected_errors_never_print_their_text():
    def job():
        raise ValueError("https://example.com/?token=secret")

    with pytest.raises(SystemExit) as exit_info:
        session.run(job)
    assert exit_info.value.code == "Failed: unexpected ValueError"


def test_requests_have_a_timeout():
    assert session.new_session().request_session.request.keywords == {"timeout": 30}


@pytest.mark.parametrize("available", [True, False])
def test_the_version_survives_when_a_track_is_unavailable(available):
    artist = {"id": 1, "name": "Band", "type": "MAIN"}
    raw = {
        "id": 7,
        "title": "Song",
        "version": "Remastered",
        "duration": 60,
        "trackNumber": 1,
        "volumeNumber": 1,
        "explicit": False,
        "popularity": 0,
        "streamReady": available,
        "allowStreaming": available,
        "stemReady": False,
        "djReady": False,
        "payToStream": False,
        "premiumStreamingOnly": False,
        "adSupportedStreamReady": False,
        "streamStartDate": None,
        "artist": artist,
        "artists": [artist],
        "album": None,
    }
    track = session.new_session().parse_track(raw)
    assert (track.available, track.version) == (available, "Remastered")
