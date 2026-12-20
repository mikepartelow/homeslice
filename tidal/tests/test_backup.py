import json
from types import SimpleNamespace

import pytest

from tests.fakes import Playlist
from tidal_jobs import backup, session


@pytest.fixture
def configure(tmp_path, monkeypatch):
    def write(**config):
        path = tmp_path / "config.json"
        path.write_text(json.dumps(config))
        monkeypatch.setenv("PATH_TO_CONFIG", str(path))
        monkeypatch.setenv("PATH_TO_CREDS", "unused")
        monkeypatch.setenv("RATE_LIMIT_SLEEP_SECONDS", "0")
        return path

    return write


@pytest.fixture
def tidal(monkeypatch):
    def use(playlist):
        fake = SimpleNamespace(playlist=lambda playlist_id: playlist)
        monkeypatch.setattr(session, "sign_in", lambda path: fake)

    return use


class Repo:
    def __init__(self):
        self.saved = []

    def save(self, *args):
        self.saved.append(args)
        return True


@pytest.fixture
def repo(monkeypatch):
    fake = Repo()
    monkeypatch.setattr(backup.BackupRepo, "from_env", lambda: fake)
    return fake


def test_pushes_the_playlist(configure, tidal, repo):
    configure(playlist_id="p", playlist_name="mix")
    tidal(Playlist("123"))
    backup.backup()
    ((filename, content, message),) = repo.saved
    assert (filename, message) == ("mix.json", "mix: 3 tracks")
    assert [t["id"] for t in json.loads(content)] == [1, 2, 3]


def test_a_partial_playlist_never_replaces_the_backup(configure, tidal, repo):
    configure(playlist_id="p", playlist_name="mix")
    tidal(Playlist("12", count=3))
    with pytest.raises(session.JobError, match="2 of 3"):
        backup.backup()
    assert repo.saved == []


def test_output_writes_a_file_and_needs_no_git_settings(configure, tidal, tmp_path):
    configure(playlist_id="p", playlist_name="mix")
    tidal(Playlist("1"))
    backup.backup(tmp_path)
    assert len(json.loads((tmp_path / "mix.json").read_text())) == 1


@pytest.mark.parametrize("name", ["", "../mix", "a/b"])
def test_rejects_a_name_that_leaves_the_folder(configure, name):
    path = configure(playlist_id="p", playlist_name=name)
    with pytest.raises(session.JobError):
        backup.Config.load(path)
