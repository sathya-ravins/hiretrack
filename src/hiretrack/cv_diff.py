"""Word-level diff between two CV versions.

A line diff is too coarse for a CV, where one bullet often changes by a few words.
Splitting into words and whitespace keeps the layout when the segments are joined.
"""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

Op = Literal["equal", "insert", "delete"]
_TOKEN = re.compile(r"\s+|\S+")


@dataclass(frozen=True, slots=True)
class Segment:
    op: Op
    text: str


def _words(tokens: list[str]) -> int:
    return sum(1 for token in tokens if not token.isspace())


def diff_words(base: str, head: str) -> tuple[list[Segment], int, int]:
    """Return the segments that turn base into head, plus words added and removed."""
    old, new = _TOKEN.findall(base), _TOKEN.findall(head)
    # autojunk would treat common words as noise on texts over 200 tokens, which is
    # most CVs, and give a much noisier diff.
    matcher = SequenceMatcher(a=old, b=new, autojunk=False)
    segments: list[Segment] = []
    added = removed = 0

    def emit(op: Op, tokens: list[str]) -> None:
        if not tokens:
            return
        text = "".join(tokens)
        if segments and segments[-1].op == op:
            segments[-1] = Segment(op, segments[-1].text + text)
        else:
            segments.append(Segment(op, text))

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            emit("equal", old[i1:i2])
            continue
        emit("delete", old[i1:i2])
        emit("insert", new[j1:j2])
        removed += _words(old[i1:i2])
        added += _words(new[j1:j2])
    return segments, added, removed
