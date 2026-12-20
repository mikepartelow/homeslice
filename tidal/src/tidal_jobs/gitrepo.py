"""Committing one file to a remote Git repository."""

import os
import shlex
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from tidal_jobs.session import JobError, require_env

TIMEOUT_SECONDS = 300


@dataclass(frozen=True)
class BackupRepo:
    """Where backups go, and who signs the commits."""

    url: str
    author_name: str
    author_email: str
    private_key: Path
    known_hosts: Path

    @classmethod
    def from_env(cls) -> "BackupRepo":
        return cls(
            url=require_env("GITHUB_BACKUP_GIT_CLONE_URL"),
            author_name=require_env("GITHUB_BACKUP_AUTHOR_NAME"),
            author_email=require_env("GITHUB_BACKUP_AUTHOR_EMAIL"),
            private_key=Path(require_env("GITHUB_BACKUP_PRIVATE_KEY_PATH")),
            known_hosts=Path(require_env("GITHUB_BACKUP_SSH_KNOWN_HOSTS_PATH")),
        )

    def save(self, filename: str, content: str, message: str) -> bool:
        """Commit and push one file. Return False if it was already up to date."""
        with tempfile.TemporaryDirectory() as directory:
            clone = Path(directory) / "clone"
            self._git("clone", "--quiet", "--depth=1", "--", self.url, str(clone))
            (clone / filename).write_text(content, encoding="utf-8")
            self._git("-C", str(clone), "add", "--", filename)
            if not self._git("-C", str(clone), "status", "--porcelain"):
                return False
            self._git("-C", str(clone), "commit", "--quiet", f"--message={message}")
            self._git("-C", str(clone), "push", "--quiet", "origin", "HEAD")
            return True

    def _git(self, *args: str) -> str:
        ssh = [
            "ssh",
            *("-i", str(self.private_key)),
            *("-o", f"UserKnownHostsFile={self.known_hosts}"),
            *("-o", "StrictHostKeyChecking=yes"),
            *("-o", "IdentitiesOnly=yes"),
            *("-o", "BatchMode=yes"),
        ]
        identity = {
            f"GIT_{role}_{field}": value
            for role in ("AUTHOR", "COMMITTER")
            for field, value in (("NAME", self.author_name), ("EMAIL", self.author_email))
        }
        command = next(arg for arg in args if arg in {"clone", "add", "status", "commit", "push"})
        try:
            result = subprocess.run(  # noqa: S603
                ["git", *args],  # noqa: S607
                env={**os.environ, **identity, "GIT_SSH_COMMAND": shlex.join(ssh)},
                capture_output=True,
                text=True,
                check=True,
                timeout=TIMEOUT_SECONDS,
            )
        except subprocess.CalledProcessError as error:
            raise JobError(f"git {command} failed: {error.stderr.strip()}") from None
        except subprocess.TimeoutExpired:
            raise JobError(f"git {command} timed out") from None
        return result.stdout
