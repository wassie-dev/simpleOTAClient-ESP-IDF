"""Fail when a workflow job could run anywhere but a GitHub-hosted runner.

Usage: python3 scripts/check_runner_labels.py [DIR]   (default: .github/workflows)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HOSTED = re.compile(r"(?:ubuntu|windows|macos)-[A-Za-z0-9.-]+")
LINE = re.compile(r"( *)((?:-(?: +|$))*)(.*)")
PLAIN_KEY = re.compile(r"([A-Za-z0-9_.-]+):(?:\s+(.*))?")
QUOTED = re.compile(r"""(?:"(?:[^"\\]|\\.)*"|'(?:[^']|'')*')\s*(?:#.*)?""")
KEY_SEPARATOR = re.compile(r":(?:\s|$)")
BLOCK_SCALAR = re.compile(r"[|>][1-9+-]*")
PROPERTIES = re.compile(r"^(?:[!&][^\s\[\]{},]*\s*)+")
COMMENT = re.compile(r"(?:^|\s)#.*")
LINE_BREAK = re.compile(r"\r\n|\r|\n")
UNREAD_BREAK = re.compile(r"[\x85\u2028\u2029]")


def flow_is_open(node: str) -> bool:
    bare = re.sub(r"\\.", "", node)
    return (
        not node.endswith({"[": "]", "{": "}"}[node[0]])
        or bare.count("[") != bare.count("]")
        or bare.count("{") != bare.count("}")
        or any(bare.count(quote) % 2 for quote in "\"'")
    )


def problems(text: str) -> list[str]:
    unread = UNREAD_BREAK.search(text)
    if unread:
        number = text.count("\n", 0, unread.start()) + 1
        return [f"{number}: line break the scanner does not read"]
    lines = LINE_BREAK.split(text)
    found = []
    block = -1
    items: list[int] = []
    for number, line in enumerate(lines, 1):
        indent, dashes, content = LINE.fullmatch(line).groups()
        if block >= 0 and (not line.strip() or len(indent) > block):
            continue
        block = -1
        if not content or content.startswith("#"):
            continue
        column = len(indent) + len(dashes)
        while items and len(indent) < items[-1]:
            items.pop()
        if dashes:
            items.append(column)
        key = PLAIN_KEY.fullmatch(content)
        name = key.group(1).lower() if key else None
        value = (key.group(2) or "") if key else content
        node = PROPERTIES.sub("", value)
        plain = COMMENT.sub("", node).strip()
        if node[:1] in ("'", '"'):
            if not QUOTED.fullmatch(node):
                found.append(f"{number}: quoted text must end on its line")
        elif plain[:1] == "{" and (key or not dashes):
            found.append(f"{number}: flow mappings are only read as list items")
        elif plain[:1] in ("[", "{"):
            if flow_is_open(plain):
                found.append(f"{number}: a flow collection must end on its line")
        elif plain[:1] == "*":
            found.append(f"{number}: aliases are not read")
        elif not key and KEY_SEPARATOR.search(plain):
            found.append(f"{number}: key is not a plain key")
        elif key and BLOCK_SCALAR.fullmatch(plain):
            block = column
        if name == "runs-on":
            following = next((rest for rest in lines[number:] if rest.strip()), "")
            if not HOSTED.fullmatch(plain):
                found.append(f"{number}: runs-on is not one GitHub-hosted label")
            elif len(following) - len(following.lstrip(" ")) > column:
                found.append(f"{number}: runs-on continues on the next line")
        if name == "uses" and not items and not value.startswith("./"):
            found.append(f"{number}: a job uses a reusable workflow from elsewhere")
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
