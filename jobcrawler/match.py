from __future__ import annotations

import re
from dataclasses import dataclass

from .profile import Profile


_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = (text or "").lower()
    text = _WS.sub(" ", text).strip()
    return text


@dataclass(frozen=True)
class MatchResult:
    score: float
    matched_keywords: list[str]
    is_remote: bool


def _contains(text: str, needle: str) -> bool:
    return needle and needle in text


def score_text(profile: Profile, *, title: str | None, summary: str | None, content: str | None) -> MatchResult:
    haystack = normalize(" ".join([title or "", summary or "", content or ""]))

    matched: list[str] = []
    raw = 0.0
    max_possible = 0.0

    for kw in profile.must_have_keywords:
        kw_n = normalize(kw)
        if not kw_n:
            continue
        max_possible += 3.0
        if _contains(haystack, kw_n):
            raw += 3.0
            matched.append(kw)

    for kw in profile.nice_to_have_keywords:
        kw_n = normalize(kw)
        if not kw_n:
            continue
        max_possible += 1.0
        if _contains(haystack, kw_n):
            raw += 1.0
            matched.append(kw)

    for kw in profile.exclude_keywords:
        kw_n = normalize(kw)
        if not kw_n:
            continue
        # exclusion penalty is strong but doesn't instantly drop to 0
        if _contains(haystack, kw_n):
            raw -= 3.0

    # simple remote detection
    is_remote = "remote" in haystack
    if profile.location_keywords:
        for lk in profile.location_keywords:
            lk_n = normalize(lk)
            if lk_n and lk_n in haystack:
                if lk_n == "remote":
                    is_remote = True
                # small boost for matching location hints
                raw += 0.25
                max_possible += 0.25

    if max_possible <= 0:
        base = 0.0
    else:
        base = raw / max_possible

    # clamp
    base = max(0.0, min(1.0, base))

    if profile.remote_only and not is_remote:
        base *= 0.2

    return MatchResult(score=base, matched_keywords=sorted(set(matched)), is_remote=is_remote)
