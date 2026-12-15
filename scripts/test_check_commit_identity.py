import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_commit_identity import GITHUB, OWNER, Commit, problems

SCRIPT = Path(__file__).resolve().parent / "check_commit_identity.py"
OTHER = ("Someone Else", "someone@example.com")


def commit(author=OWNER, committer=OWNER, message="Fix the retry delay\n"):
    return Commit("0" * 40, author, committer, message)


class ProblemsTest(unittest.TestCase):
    def test_owner_commit_passes(self):
        self.assertEqual(problems(commit()), [])

    def test_github_may_commit_for_the_owner(self):
        self.assertEqual(problems(commit(committer=GITHUB)), [])

    def test_other_author_fails(self):
        self.assertTrue(problems(commit(author=OTHER)))

    def test_co_author_trailer_fails(self):
        message = "Fix it\n\nCo-authored-by: Helper <helper@example.com>\n"
        self.assertTrue(problems(commit(message=message)))

    def test_generated_with_footer_fails(self):
        message = "Fix it\n\nGenerated with [Tool](https://example.com)\n"
        self.assertTrue(problems(commit(message=message)))


class RangeTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.git("init", "-q")

    def git(self, *args, env=None):
        return subprocess.run(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=self.dir.name, env=env, check=True, capture_output=True, text=True,
        ).stdout.strip()

    def commit(self, identity, message):
        name, email = identity
        env = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email,
                   GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email)
        self.git("commit", "-q", "--allow-empty", "-m", message, env=env)
        return self.git("rev-parse", "HEAD")

    def check(self, base, head):
        return subprocess.run(
            [sys.executable, str(SCRIPT), base, head],
            cwd=self.dir.name, capture_output=True,
        ).returncode

    def test_only_the_range_is_checked(self):
        self.commit(OWNER, "Start")
        base = self.commit(OTHER, "Old work\n\nCo-authored-by: Someone <a@example.com>")
        head = self.commit(OWNER, "New work")
        self.assertEqual(self.check(base, head), 0)
        head = self.commit(OTHER, "More work")
        self.assertEqual(self.check(base, head), 1)


if __name__ == "__main__":
    unittest.main()
