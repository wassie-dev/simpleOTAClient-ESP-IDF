import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_suppressions import lacks_reason

SCRIPT = Path(__file__).resolve().parent / "check_suppressions.py"


class LacksReasonTest(unittest.TestCase):
    def test_suppression_without_reason_fails(self):
        for line in [
            "foo();  // NOLINT",
            "foo();  // NOLINT(bugprone-x)",
            "// NOLINTNEXTLINE(readability-magic-numbers)",
            "// NOLINTBEGIN(cert-err33-c)",
            "// NOLINTEND",
            '#pragma GCC diagnostic ignored "-Wunused"',
            '#pragma clang diagnostic ignored "-Wformat"',
            "// cppcheck-suppress nullPointer",
            "// cppcheck-suppress-begin [nullPointer, uninitvar]",
        ]:
            with self.subTest(line):
                self.assertTrue(lacks_reason(line))

    def test_suppression_with_reason_passes(self):
        for line in [
            "foo();  // NOLINT(bugprone-x) caller owns the buffer",
            "// NOLINTNEXTLINE(readability-magic-numbers) protocol constant",
            '#pragma GCC diagnostic ignored "-Wunused"  // used only on esp32',
            "// cppcheck-suppress nullPointer checked by the caller",
        ]:
            with self.subTest(line):
                self.assertFalse(lacks_reason(line))


class AddedLinesTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.git("init", "-q")
        self.base = self.commit("src/ota.c", "int a;  // NOLINT\n")

    def git(self, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="Dev", GIT_AUTHOR_EMAIL="dev@example.com",
                   GIT_COMMITTER_NAME="Dev", GIT_COMMITTER_EMAIL="dev@example.com")
        return subprocess.run(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=self.dir.name, env=env, check=True, capture_output=True, text=True,
        ).stdout.strip()

    def commit(self, path, text):
        file = Path(self.dir.name, path)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        self.git("add", path)
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def check(self, head):
        return subprocess.run(
            [sys.executable, str(SCRIPT), self.base, head],
            cwd=self.dir.name, capture_output=True,
        ).returncode

    def test_existing_suppressions_are_not_judged(self):
        head = self.commit("src/ota.c", "int a;  // NOLINT\nint b;\n")
        self.assertEqual(self.check(head), 0)

    def test_added_suppression_without_reason_fails(self):
        head = self.commit("src/ota.cpp", "int b;  // NOLINT\n")
        self.assertEqual(self.check(head), 1)


if __name__ == "__main__":
    unittest.main()
