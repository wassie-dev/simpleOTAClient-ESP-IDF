import unittest
from pathlib import Path

from check_suppressions import lacks_reason
from git_repo import GitRepo

SCRIPT = Path(__file__).resolve().parent / "check_suppressions.py"


class LacksReasonTest(unittest.TestCase):
    def test_suppression_without_reason_fails(self):
        for line in [
            "foo();  // NOLINT",
            "foo();  // NOLINT(bugprone-x)",
            "foo();  // NOLINT (bugprone-x)",
            "foo();  // NOLINT x",
            "foo();  // NOLINT(a) why // NOLINT",
            "/* NOLINT */ int bb;",
            "// NOLINTNEXTLINE(readability-magic-numbers)",
            "// NOLINTBEGIN(cert-err33-c)",
            "// NOLINTEND",
            '#pragma GCC diagnostic ignored "-Wunused"',
            '#pragma clang diagnostic ignored "-Wformat"',
            "#pragma GCC diagnostic \\",
            "#pragma clang diagnostic push \\",
            '_Pragma("GCC diagnostic ignored \\"-Wunused\\"")',
            "// cppcheck-suppress nullPointer",
            "// cppcheck-suppress-begin [nullPointer, uninitvar]",
        ]:
            with self.subTest(line):
                self.assertTrue(lacks_reason(line))

    def test_suppression_with_reason_passes(self):
        for line in [
            "foo();  // NOLINT(bugprone-x) caller owns the buffer",
            "/* NOLINT(bugprone-x) caller owns it */ int bb;",
            "// NOLINTNEXTLINE(readability-magic-numbers) protocol constant",
            '#pragma GCC diagnostic ignored "-Wunused"  // used only on esp32',
            '_Pragma("GCC diagnostic ignored \\"-Wunused\\"")  // used only on esp32',
            "// cppcheck-suppress nullPointer checked by the caller",
            "#pragma GCC diagnostic /* used only on esp32 */ \\",
            '#define IGNORE_FMT _Pragma("GCC diagnostic push") \\',
            'x = "pragma \\',
        ]:
            with self.subTest(line):
                self.assertFalse(lacks_reason(line))


class AddedLinesTest(unittest.TestCase):
    def setUp(self):
        self.repo = GitRepo(self)
        self.base = self.repo.commit({"src/a.c": "int a;  // NOLINT\nint b;  // NOLINT\n"})

    def test_existing_and_removed_suppressions_are_not_judged(self):
        head = self.repo.commit({"src/a.c": "int a;  // NOLINT\nint c;\n"})
        self.assertEqual(self.repo.check(SCRIPT, self.base, head), 0)

    def test_added_suppression_without_reason_fails(self):
        for path in [
            "src/new.c", "src/b.cc", 'src/odd"\tname.cpp', "src/c.cxx",
            "include/ota api.h", "include/d.hpp", "examples/Basic/Basic.ino",
        ]:
            with self.subTest(path):
                self.repo.git("checkout", "-q", self.base)
                head = self.repo.commit({
                    ".gitattributes": "* binary\n",
                    "src/a.c": "int c;\n",
                    path: "int d;  // NOLINT\n",
                })
                self.assertEqual(self.repo.check(SCRIPT, self.base, head), 1)

    def test_other_files_are_not_judged(self):
        head = self.repo.commit({"notes.md": "NOLINT\n"})
        self.assertEqual(self.repo.check(SCRIPT, self.base, head), 0)

    def test_changes_on_the_base_branch_are_not_judged(self):
        head = self.repo.commit({"src/b.c": "int b;\n"})
        self.repo.git("checkout", "-q", self.base)
        base = self.repo.commit({"src/a.c": "int a;\n"})
        self.assertEqual(self.repo.check(SCRIPT, base, head), 0)


if __name__ == "__main__":
    unittest.main()
