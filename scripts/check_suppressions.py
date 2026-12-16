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
        ]
    )
)
WORD = re.compile(r"[^\W\d_]{2,}")
HUNK = re.compile(r"^@@ -\S+ \+(\d+)")
CONTINUED = re.compile(r"\\\s*$")
UNCLOSED_PRAGMA = re.compile(r'\b_Pragma\s*(?:\((?:[^)"]|"(?:[^"\\]|\\.)*")*)?$')


def lacks_reason(text: str) -> bool:
    directives = list(DIRECTIVE.finditer(text))
    if not directives:
        return False
    comment = text[directives[-1].end():].split("*/", 1)[0]
    return not WORD.search(comment)


def joins_next(text: str) -> bool:
    return bool(CONTINUED.search(text) or UNCLOSED_PRAGMA.search(text))


def join(text: str, following: str) -> str:
    if CONTINUED.search(text):
        return CONTINUED.sub("", text) + following
    return f"{text} {following}"


def added_lines(diff: str) -> list[tuple[str, int, str]]:
    """Return each added logical line, spliced as the preprocessor would."""
    added = []
    path = ""
    in_hunk = False
    joining = False
    number = 0
    for line in diff.splitlines():
        if line.startswith("diff "):
            in_hunk = False
        elif in_hunk:
            if line.startswith("+"):
                if joining:
                    start_path, start, text = added[-1]
                    added[-1] = (start_path, start, join(text, line[1:]))
                else:
                    added.append((path, number, line[1:]))
                joining = joins_next(added[-1][2])
                number += 1
        elif line.startswith("+++ "):
            path = line[4:].rstrip("\t")
        elif hunk := HUNK.match(line):
            in_hunk = True
            joining = False
            number = int(hunk.group(1))
    return added


def main(base: str, head: str) -> int:
    diff = subprocess.run(
        ["git", "diff", "-U0", "--text", "--no-ext-diff", "--no-prefix",
         f"{base}...{head}", "--", *PATHSPECS],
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
