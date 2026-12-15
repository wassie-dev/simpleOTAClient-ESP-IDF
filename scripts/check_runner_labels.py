"""Fail when a workflow job could run anywhere but a GitHub-hosted runner.

Usage: python3 scripts/check_runner_labels.py [DIR]   (default: .github/workflows)

Every runs-on in every file of DIR must be a GitHub-hosted label (ubuntu-*,
windows-*, macos-*) written inline, as a flow list or as a block list.
Self-hosted labels, runner groups, expressions and anything else that cannot
be read this way fail.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HOSTED = re.compile(r"(?:ubuntu|windows|macos)-[A-Za-z0-9.-]+")
RUNS_ON = re.compile(r"""^(\s*)(?:runs-on|"runs-on"|'runs-on')\s*:(.*)$""")
BLOCK_ITEM = re.compile(r"^(\s*)-\s+(.*)$")
TRAILING_COMMENT = re.compile(r"(?:^|\s+)#.*$")


def scalar(text: str) -> str:
    value = TRAILING_COMMENT.sub("", text).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def labels(value: str, following: list[str], indent: int) -> list[str] | None:
    if value.startswith("[") and value.endswith("]"):
        return [scalar(item) for item in value[1:-1].split(",")]
    if value:
        return [scalar(value)]
    items = []
    for line in following:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = BLOCK_ITEM.match(line)
        if item and len(item.group(1)) >= indent:
            items.append(scalar(item.group(2)))
        elif len(line) - len(line.lstrip()) > indent:
            return None
        else:
            break
    return items


def problems(text: str) -> list[str]:
    lines = text.splitlines()
    found = []
    for number, line in enumerate(lines, 1):
        if "runs-on" not in TRAILING_COMMENT.sub("", line):
            continue
        key = RUNS_ON.match(line)
        if not key:
            found.append(f"{number}: runs-on could not be read")
            continue
        value = TRAILING_COMMENT.sub("", key.group(2)).strip()
        runner = labels(value, lines[number:], len(key.group(1)))
        if not runner or not all(HOSTED.fullmatch(label) for label in runner):
            found.append(f"{number}: runs-on is not a GitHub-hosted label")
    return found


def main(directory: str) -> int:
    found = [
        f"{path}:{issue}"
        for path in sorted(Path(directory).iterdir())
        if path.is_file()
        for issue in problems(path.read_text(encoding="utf-8", errors="replace"))
    ]
    print("\n".join(found) or "Every job runs on a GitHub-hosted runner.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows"))
