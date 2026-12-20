import subprocess
from pathlib import Path

import pytest

from tidal_jobs.gitrepo import BackupRepo
from tidal_jobs.session import JobError


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def remote(tmp_path):
    """A bare repository with one commit, like a real backup repository."""
    bare, seed = tmp_path / "remote.git", tmp_path / "seed"
    git("init", "--quiet", "--bare", "--initial-branch=main", str(bare))
    git("clone", "--quiet", str(bare), str(seed))
    (seed / "README.md").write_text("backups")
    git("-C", str(seed), "add", ".")
    who = ("-c", "user.name=seed", "-c", "user.email=seed@example.com")
    git("-C", str(seed), *who, "commit", "--quiet", "--message=start")
    git("-C", str(seed), "push", "--quiet", "origin", "HEAD:main")
    return bare


@pytest.fixture
def repo(remote):
    return BackupRepo(f"file://{remote}", "It's me", "me@example.com", Path("k"), Path("h"))


def test_pushes_a_new_file(remote, repo):
    assert repo.save("mix tape.json", "[]", "mix tape: 0 tracks")
    assert git("-C", str(remote), "show", "main:mix tape.json") == "[]"
    log = git("-C", str(remote), "log", "-1", "--format=%an|%ae|%cn|%s", "main").strip()
    assert log == "It's me|me@example.com|It's me|mix tape: 0 tracks"


def test_an_unchanged_file_makes_no_commit(remote, repo):
    repo.save("a.json", "[]", "first")
    assert not repo.save("a.json", "[]", "second")
    assert git("-C", str(remote), "rev-list", "--count", "main").strip() == "2"


def test_reports_the_git_command_that_failed(tmp_path):
    repo = BackupRepo(f"file://{tmp_path}/nope", "n", "e", Path("k"), Path("h"))
    with pytest.raises(JobError, match="git clone failed"):
        repo.save("a.json", "[]", "message")
