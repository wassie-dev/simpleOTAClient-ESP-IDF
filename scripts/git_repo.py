"""Temporary git repository shared by the script tests."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DEV = ("Dev", "dev@example.com")


class GitRepo:
    def __init__(self, test: unittest.TestCase):
        directory = tempfile.TemporaryDirectory()
        test.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.git("init", "-q")

    def git(self, *args: str, identity: tuple[str, str] = DEV) -> str:
        name, email = identity
        env = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email,
                   GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email)
        return subprocess.run(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=self.path, env=env, check=True, capture_output=True, text=True,
        ).stdout.strip()

    def commit(self, files: dict[str, str] | None = None,
               identity: tuple[str, str] = DEV, message: str = "Change") -> str:
        for name, text in (files or {}).items():
            file = self.path / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message, identity=identity)
        return self.git("rev-parse", "HEAD")

    def run(self, script: Path, base: str, head: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(script), base, head],
            cwd=self.path, capture_output=True, text=True,
        )

    def check(self, script: Path, base: str, head: str) -> int:
        return self.run(script, base, head).returncode
