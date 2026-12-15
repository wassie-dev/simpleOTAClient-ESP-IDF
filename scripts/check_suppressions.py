"""Fail when a C or C++ line added in a range suppresses a lint without saying why.

Usage: python3 scripts/check_suppressions.py BASE HEAD

Judges only lines that HEAD adds since its merge base with BASE. A suppression
(NOLINT, NOLINTNEXTLINE, NOLINTBEGIN, NOLINTEND, cppcheck-suppress and its
-begin/-end forms, #pragma GCC or clang diagnostic ignored) and its rule names
must be followed on the same line by a word saying why. A pragma takes its
reason as a trailing comment: #pragma GCC diagnostic ignored "-Wx"  // why
"""

from __future__ import annotations

import re
import subprocess
import sys

EXTENSIONS = (".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".ino")
DIRECTIVE = re.compile(
    "|".join(
        [
            r"\bNOLINT(?:NEXTLINE|BEGIN|END)?\b(?:\([^)]*\))?",
            r"\bcppcheck-suppress(?:-[a-z]+)?(?:\s*\[[^\]]*\]|\s+[\w:.-]+)?",
            r"#\s*pragma\s+(?:GCC|clang)\s+diagnostic\s+ignored\b\s*(?:\"[^\"]*\")?",
        ]
    )
)
WORD = re.compile(r"[^\W\d_]{2,}")
HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def lacks_reason(text: str) -> bool:
    directives = list(DIRECTIVE.finditer(text))
    return bool(directives) and not WORD.search(text, directives[-1].end())


def added_lines(diff: str) -> list[tuple[str, int, str]]:
    added = []
    path = ""
    old_left = new_left = number = 0
    for line in diff.splitlines():
        if old_left or new_left:
            if line.startswith("-"):
                old_left -= 1
            elif line.startswith("+"):
                added.append((path, number, line[1:]))
                number += 1
                new_left -= 1
        elif line.startswith("+++ "):
            path = line.removeprefix("+++ b/")
        elif hunk := HUNK.match(line):
            old_count, start, new_count = hunk.groups()
            old_left = int(old_count or 1)
            new_left = int(new_count or 1)
            number = int(start)
    return added


def main(base: str, head: str) -> int:
    diff = subprocess.run(
        [
            "git", "-c", "core.quotePath=false", "diff", "-U0", "--find-renames",
            "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/",
            f"{base}...{head}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found = [
        f"{path}:{number}: suppression has no reason; say why after the directive."
        for path, number, text in added_lines(diff)
        if path.endswith(EXTENSIONS) and lacks_reason(text)
    ]
    print("\n".join(found) or "Every added suppression gives a reason.")
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
