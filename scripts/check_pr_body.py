"""Fail when a pull request body runs over 150 words or contains an em dash.

Usage: PR_BODY="..." python3 scripts/check_pr_body.py

Words are whitespace-separated tokens with a letter or digit, counted after
dropping HTML comments and URLs, so links never count.
"""

from __future__ import annotations

import html
import os
import re
import sys

MAX_WORDS = 150
EM_DASH = "\u2014"
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
URL = re.compile(r"https?://\S+")
HAS_ALNUM = re.compile(r"[^\W_]")


def word_count(body: str) -> int:
    text = URL.sub("", HTML_COMMENT.sub("", body))
    return sum(1 for token in text.split() if HAS_ALNUM.search(token))


def problems(body: str) -> list[str]:
    found = []
    words = word_count(body)
    if words > MAX_WORDS:
        found.append(f"PR body has {words} words; keep it to {MAX_WORDS}.")
    if EM_DASH in html.unescape(body):
        found.append("PR body contains an em dash; use a colon, comma or parentheses.")
    return found


def main() -> int:
    found = problems(os.environ.get("PR_BODY", ""))
    print("\n".join(found) or "PR body is within the limits.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
