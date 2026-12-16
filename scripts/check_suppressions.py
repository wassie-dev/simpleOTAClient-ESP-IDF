"""Fail when an added C or C++ line has a suppression without a reason, a split pragma
or a preprocessor line obscured by %: or a block comment.

Usage: python3 scripts/check_suppressions.py BASE HEAD
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterator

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
SPLIT_AT_END = re.compile(
    r"(?:^\s*#\s*(?:pragma\b.*|p(?:r(?:a(?:g(?:ma?)?)?)?)?)?|(?<!\w)_(?:P(?:r(?:a(?:g(?:ma?)?)?)?)?)?)\\\s*$"
)
PRAGMA_OPERATOR = re.compile(r"\b_Pragma\s*(?:\(|$)")
CLOSED_PRAGMA_OPERATOR = re.compile(r'\b_Pragma\s*\((?:"(?:[^"\\]|\\.)*"|[^"()])*\)')
PREPROCESSOR = re.compile(r"^\s*(?:#|%:)")
COMMENT_BEFORE_NAME = re.compile(r"^\s*#\s*/\*")
NO_REASON = "suppression has no reason; say why inside the comment."
SPLIT = "pragma split across lines; keep the whole pragma on one line."
OBSCURED = "preprocessor line uses %: or a /* comment in a pragma or before the directive name; use # and //."


def lacks_reason(text: str) -> bool:
    directives = list(DIRECTIVE.finditer(text))
    ends = [directive.start() for directive in directives[1:]] + [len(text)]
    return any(
        not WORD.search(text[directive.end():end].split("*/", 1)[0])
        for directive, end in zip(directives, ends)
    )


def is_split_pragma(text: str) -> bool:
    unclosed = len(PRAGMA_OPERATOR.findall(text)) > len(CLOSED_PRAGMA_OPERATOR.findall(text))
    return unclosed or bool(SPLIT_AT_END.search(text))


def is_obscured_directive(text: str) -> bool:
    if not PREPROCESSOR.match(text):
        return False
    commented = "/*" in text and ("pragma" in text or bool(COMMENT_BEFORE_NAME.match(text)))
    return "%:" in text or commented


def problem(text: str) -> str | None:
    if is_split_pragma(text):
        return SPLIT
    if is_obscured_directive(text):
        return OBSCURED
    return NO_REASON if lacks_reason(text) else None


def added_lines(diff: str) -> Iterator[tuple[str, int, str]]:
    path = ""
    number = 0
    in_hunk = False
    for line in diff.splitlines():
        if line.startswith("diff "):
            in_hunk = False
        elif hunk := HUNK.match(line):
            in_hunk = True
            number = int(hunk.group(1))
        elif in_hunk:
            if line.startswith("+"):
                yield path, number, line[1:]
                number += 1
        elif line.startswith("+++ "):
            path = line[4:].rstrip("\t")


def main(base: str, head: str) -> int:
    diff = subprocess.run(
        ["git", "diff", "-U0", "--text", "--no-ext-diff", "--no-prefix",
         f"{base}...{head}", "--", *PATHSPECS],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found = [
        f"{path}:{number}: {message}"
        for path, number, text in added_lines(diff)
        if (message := problem(text))
    ]
    print("\n".join(found) or "Every added suppression gives a reason.")
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
