import unittest
from pathlib import Path

from check_suppressions import NO_REASON, OBSCURED, SPLIT, problem
from git_repo import GitRepo

SCRIPT = Path(__file__).resolve().parent / "check_suppressions.py"
REASONED = "int v{};  // NOLINT(bugprone-x) caller owns it"
LINES = {
    NO_REASON: [
        "foo();  // NOLINT", "foo();  // NOLINT(bugprone-x)", "foo();  // NOLINT x",
        "/* NOLINT */ int bb;", "// NOLINTNEXTLINE(readability-magic-numbers)", "// NOLINTEND",
        "// NOLINTBEGIN(cert-err33-c)",
        '#pragma clang diagnostic ignored "-Wformat"', "// cppcheck-suppress-begin [nullPointer, uninitvar]",
        '_Pragma("GCC diagnostic ignored \\"-Wunused\\"")',
        "foo();  // NOLINT(a) why // NOLINT",
        "/* NOLINT */ int bb;  // NOLINT(bugprone-x) caller owns it",
        "foo();  // NOLINT // cppcheck-suppress nullPointer checked by the caller",
    ],
    SPLIT: [
        "#pragma GCC \\", "  #  pragma GCC diagnostic /* used only on esp32 */ \\", "#prag\\", "#\\",
        '#pragma GCC diagnostic ignored "-Wall"  // used only on esp32 \\  ', "_Pragma(",
        '_Pragma("GCC diagnostic ignored \\"-Wall\\"" \\', "#define QUIET _Prag\\",
        '#define QUIET _Pragma("GCC diagnostic push") _Pragma(\\', "#define QUIET _Pragma",
    ],
    OBSCURED: [
        '#pragma /* used only on esp32 */ GCC diagnostic ignored "-Wall"', "#pragma GCC diagnostic /*",
        '  # /**/ pragma GCC diagnostic ignored "-Wall"  // used only on esp32',
        '%:pragma GCC diagnostic ignored "-Wall"  // used only on esp32', "#define HASH %:", "#/*", "  # /*",
    ],
    None: [
        "/* NOLINT(bugprone-x) caller owns it */ int bb;", "// cppcheck-suppress nullPointer checked by the caller",
        '#pragma GCC diagnostic ignored "-Wunused"  // used only on esp32',
        '_Pragma("GCC diagnostic ignored \\"-Wunused\\"")  // used only on esp32',
        "foo();  // NOLINT(a) why // NOLINT(b) because", '#define IGNORE_FMT _Pragma("GCC diagnostic push") \\',
        "#define USE_PRAGMA_ONCE 1 \\", 'x = "pragma \\', "#define LOG_PREFIX_\\", "int my_\\",
        "// prefer _Pragma over #pragma in macros", "#define DIAG(x) _Pragma(#x) // stringizes the pragma text",
        "#endif /* SOTA_SIGNED_UPDATES */", "/* see the pragma note */ int x;",
    ],
}


class ProblemTest(unittest.TestCase):
    def test_each_line_is_judged_on_its_own(self):
        for expected, lines in LINES.items():
            for line in lines:
                with self.subTest(line):
                    self.assertEqual(problem(line), expected)


class DiffTest(unittest.TestCase):
    def setUp(self):
        self.repo = GitRepo(self)
        self.base = self.repo.commit({"src/a.c": self.source({})})

    def source(self, changes: dict[int, str]) -> str:
        return "".join(changes.get(i, f"int v{i};") + "\n" for i in range(1, 21))

    def check(self, changes: dict[int, str], expected: list[str]) -> None:
        head = self.repo.commit({"src/a.c": self.source(changes)})
        result = self.repo.run(SCRIPT, self.base, head)
        reported = [line for line in result.stdout.splitlines() if line.startswith("src/")]
        self.assertEqual((result.returncode, reported), (int(bool(expected)), expected))

    def test_every_hunk_reports_its_own_line(self):
        self.check({3: "int v3;  // NOLINT", 9: REASONED.format(9), 15: "int v15;  // NOLINT",
                    16: "#pragma GCC \\"},
                   [f"src/a.c:3: {NO_REASON}", f"src/a.c:15: {NO_REASON}", f"src/a.c:16: {SPLIT}"])

    def test_bare_suppression_before_a_reasoned_hunk_fails(self):
        self.check({3: "int v3;  // NOLINT \\", 15: REASONED.format(15)}, [f"src/a.c:3: {NO_REASON}"])

    def test_existing_and_removed_suppressions_are_not_judged(self):
        self.base = self.repo.commit({"src/a.c": self.source({3: "int v3;  // NOLINT", 4: "int v4;  // NOLINT"})})
        self.check({3: "int v3;  // NOLINT"}, [])

    def test_added_suppression_without_reason_fails_in_every_source_type(self):
        for path in ["src/n.c", "src/b.cc", 'src/odd"\tname.cpp', "src/c.cxx", "include/ota api.h",
                     "include/d.hpp", "examples/Basic/Basic.ino"]:
            with self.subTest(path):
                self.repo.git("checkout", "-q", self.base)
                head = self.repo.commit({".gitattributes": "* binary\n", path: "int c;\nint d;  // NOLINT\n"})
                result = self.repo.run(SCRIPT, self.base, head)
                reported = {'src/odd"\tname.cpp': '"src/odd\\"\\tname.cpp"'}.get(path, path)
                self.assertEqual((result.returncode, result.stdout), (1, f"{reported}:2: {NO_REASON}\n"))

    def test_issue_in_a_later_file_reports_that_file(self):
        head = self.repo.commit({"src/a.c": self.source({3: REASONED.format(3)}), "src/b.c": "int c;\nint d;  // NOLINT\n"})
        result = self.repo.run(SCRIPT, self.base, head)
        self.assertEqual((result.returncode, result.stdout), (1, f"src/b.c:2: {NO_REASON}\n"))

    def test_other_files_are_not_judged(self):
        head = self.repo.commit({"notes.md": "NOLINT\n"})
        self.assertEqual(self.repo.check(SCRIPT, self.base, head), 0)

    def test_changes_on_the_base_branch_are_not_judged(self):
        fork = self.repo.commit({"src/a.c": "int a;  // NOLINT\n"})
        head = self.repo.commit({"src/b.c": "int b;\n"})
        self.repo.git("checkout", "-q", fork)
        base = self.repo.commit({"src/a.c": "int a;\n"})
        self.assertEqual(self.repo.check(SCRIPT, base, head), 0)


if __name__ == "__main__":
    unittest.main()
