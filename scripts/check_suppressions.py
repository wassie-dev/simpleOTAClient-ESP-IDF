"""Fail when an added C or C++ suppression has no reason inside its comment.

Usage: python3 scripts/check_suppressions.py BASE HEAD
"""

from __future__ import annotations

import re
import subprocess
import sys

PATHSPECS = ("*.c", "*.cc", "*.cpp", "*.cxx", "*.h", "*.hpp", "*.ino")
DIRECTIVE = re.compile(
    "|".join(
        [
            r"\bNOLINT(?:NEXTLINE|BEGIN|END)?\b(?:\s*\([^)]*\))?",
            r"\bcppcheck-suppress(?:-[a-z]+)?(?:\s*\[[^\]]*\]|\s+[\w:.-]+)?",
            r"#\s*pragma\s+(?:GCC|clang)\s+diagnostic\s+ignored\b\s*(?:\"[^\"]*\")?",
            r'\b_Pragma\s*\(\s*"\s*(?:GCC|clang)\s+diagnostic\s+ignored\b(?:[^"\\]|\\.)*"\s*\)',
            r"(?i:pragma).*\\\s*$",
        ]
    )
)
WORD = re.compile(r"[^\W\d_]{2,}")
HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def lacks_reason(text: str) -> bool:
    directives = list(DIRECTIVE.finditer(text))
    if not directives:
        return False
    comment = text[directives[-1].end():].split("*/", 1)[0]
    return not WORD.search(comment)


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
            path = line[4:].rstrip("\t")
        elif hunk := HUNK.match(line):
            old_count, start, new_count = hunk.groups()
            old_left = int(old_count or 1)
            new_left = int(new_count or 1)
            number = int(start)
    return added


def main(base: str, head: str) -> int:
    diff = subprocess.run(
        [
            "git", "diff", "-U0", "--text", "--find-renames", "--no-color",
            "--no-ext-diff", "--no-prefix", f"{base}...{head}", "--", *PATHSPECS,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found = [
        f"{path}:{number}: suppression has no reason; say why inside the comment."
        for path, number, text in added_lines(diff)
        if lacks_reason(text)
    ]
    print("\n".join(found) or "Every added suppression gives a reason.")
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
