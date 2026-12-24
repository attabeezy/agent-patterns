"""Deterministic graders. Model grading is not used; every task has a checkable answer."""

from __future__ import annotations

import re
from typing import Any


def normalize(text: str) -> str:
    text = text.lower().replace("\u2011", "-")
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)  # 1,250 -> 1250
    return re.sub(r"\s+", " ", text)


def contains(text: str, needle: str) -> bool:
    """Case-insensitive match. Pure numbers must match as whole numbers, not substrings.
    An integer needle also matches the same number written with zero decimals ("129.00");
    the first version rejected that, found in the 2026-12-23 sweep audit (P5 a04)."""
    t, n = normalize(text), normalize(needle)
    if re.fullmatch(r"\d+", n):
        pat = rf"(?<![\d.]){re.escape(n)}(?:\.0+)?(?![\d]|\.\d)"
        return re.search(pat, t) is not None
    if re.fullmatch(r"\d+\.\d+", n):
        return re.search(rf"(?<![\d.]){re.escape(n)}(?![\d]|\.\d)", t) is not None
    return n in t


def check_text(answer: str, expect: dict[str, Any]) -> tuple[bool, str]:
    """expect keys: all_of, any_of, none_of (lists of strings). Missing keys are not checked."""
    problems = []
    for needle in expect.get("all_of", []):
        if not contains(answer, needle):
            problems.append(f"missing {needle!r}")
    any_of = expect.get("any_of", [])
    if any_of and not any(contains(answer, n) for n in any_of):
        problems.append(f"none of {any_of!r}")
    for needle in expect.get("none_of", []):
        if contains(answer, needle):
            problems.append(f"forbidden {needle!r}")
    return (not problems, "; ".join(problems) or "ok")
