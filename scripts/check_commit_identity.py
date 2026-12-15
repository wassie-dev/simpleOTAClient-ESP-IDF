"""Fail when a commit in a range has the wrong identity or an attribution.

Usage: python3 scripts/check_commit_identity.py BASE HEAD

Checks every commit reachable from HEAD and not from BASE. Author and
committer must be the owner. GitHub may commit (squash and merge) when the
author is still the owner. A message may not carry an attribution trailer
(Co-authored-by, Assisted-by, Generated-by) or a "Generated with [Tool]" footer.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass

OWNER = ("Alexander Wasserman", "61466759+xanderwasserman@users.noreply.github.com")
GITHUB = ("GitHub", "noreply@github.com")
ATTRIBUTION = re.compile(
    r"^\s*(?:co-authored|assisted|generated)-by:|^[^\w\n]*generated with \[",
    re.IGNORECASE | re.MULTILINE,
)
FIELD_SEP = "\x1f"
RECORD_SEP = "\x1e"
LOG_FORMAT = FIELD_SEP.join(["%H", "%an", "%ae", "%cn", "%ce", "%B"]) + RECORD_SEP


@dataclass(frozen=True)
class Commit:
    sha: str
    author: tuple[str, str]
    committer: tuple[str, str]
    message: str


def parse_log(output: str) -> list[Commit]:
    commits = []
    for record in output.split(RECORD_SEP):
        if not record.strip():
            continue
        sha, an, ae, cn, ce, message = record.strip("\n").split(FIELD_SEP, 5)
        commits.append(Commit(sha, (an, ae), (cn, ce), message))
    return commits


def problems(commit: Commit) -> list[str]:
    found = []
    if commit.author != OWNER:
        found.append(f"author is {commit.author[0]} <{commit.author[1]}>")
    if commit.committer != OWNER and not (
        commit.committer == GITHUB and commit.author == OWNER
    ):
        found.append(f"committer is {commit.committer[0]} <{commit.committer[1]}>")
    match = ATTRIBUTION.search(commit.message)
    if match:
        found.append(f"message contains {match.group().strip()!r}")
    return [f"{commit.sha[:7]}: {issue}" for issue in found]


def main(base: str, head: str) -> int:
    log = subprocess.run(
        ["git", "log", f"--format={LOG_FORMAT}", f"{base}..{head}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found = [issue for commit in parse_log(log) for issue in problems(commit)]
    print("\n".join(found) or "Commit identities are clean.")
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
