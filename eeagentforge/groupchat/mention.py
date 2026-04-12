"""@mention parsing for group chat messages."""
from __future__ import annotations
import re

_MENTION_RE = re.compile(r"@([a-zA-Z0-9_-]+)")


def parse_mentions(content: str) -> list[str]:
    """Extract unique @mention targets from message content.
    Returns deduplicated list preserving first-occurrence order.
    """
    seen: set[str] = set()
    result: list[str] = []
    for match in _MENTION_RE.finditer(content):
        name = match.group(1)
        if name not in seen:
            seen.add(name)
            result.append(name)
    return result
