from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests


@dataclass(frozen=True)
class FetchResult:
    url: str
    status_code: int
    content_type: str | None
    text: str | None


_robots_cache: dict[str, RobotFileParser] = {}


def _get_robots(url: str, *, timeout_seconds: int, user_agent: str) -> RobotFileParser:
    u = urlparse(url)
    base = f"{u.scheme}://{u.netloc}"
    if base in _robots_cache:
        return _robots_cache[base]

    rp = RobotFileParser()
    rp.set_url(f"{base}/robots.txt")
    try:
        # RobotFileParser uses urllib internally; fetch ourselves to control UA/timeout
        resp = requests.get(
            rp.url,
            headers={"User-Agent": user_agent},
            timeout=timeout_seconds,
        )
        if resp.ok:
            rp.parse(resp.text.splitlines())
        else:
            rp.allow_all = True  # best-effort
    except Exception:
        rp.allow_all = True  # best-effort

    _robots_cache[base] = rp
    return rp


def allowed_by_robots(url: str, *, timeout_seconds: int, user_agent: str) -> bool:
    rp = _get_robots(url, timeout_seconds=timeout_seconds, user_agent=user_agent)
    try:
        return rp.can_fetch(user_agent, url)
    except Exception:
        return True


def fetch_text(
    url: str,
    *,
    timeout_seconds: int,
    user_agent: str,
    sleep_seconds: float = 0.0,
) -> FetchResult:
    if sleep_seconds > 0:
        time.sleep(sleep_seconds)

    if not allowed_by_robots(url, timeout_seconds=timeout_seconds, user_agent=user_agent):
        return FetchResult(url=url, status_code=451, content_type=None, text=None)

    resp = requests.get(
        url,
        headers={"User-Agent": user_agent, "Accept": "text/html,application/xml;q=0.9,*/*;q=0.8"},
        timeout=timeout_seconds,
        allow_redirects=True,
    )
    ctype = resp.headers.get("content-type")
    text: Optional[str] = None
    if resp.ok:
        # only keep reasonable text responses
        if ctype and ("text" in ctype or "xml" in ctype or "html" in ctype):
            resp.encoding = resp.encoding or "utf-8"
            text = resp.text
    return FetchResult(url=str(resp.url), status_code=int(resp.status_code), content_type=ctype, text=text)

