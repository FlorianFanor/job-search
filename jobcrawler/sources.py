from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Source:
    name: str
    kind: str  # "rss"
    url: str


def default_sources() -> list[Source]:
    """
    Starter sources that are relatively easy to ingest.
    Note: availability/structure can change; you can add your own RSS/search feeds later.
    """
    return [
        Source(name="Remotive", kind="rss", url="https://remotive.com/remote-jobs/feed"),
        Source(name="WeWorkRemotely", kind="rss", url="https://weworkremotely.com/categories/remote-programming-jobs.rss"),
        Source(name="RemoteOK", kind="rss", url="https://remoteok.com/remote-dev-jobs.rss"),
    ]


def to_public_dict(s: Source) -> dict[str, str]:
    return {"name": s.name, "kind": s.kind, "url": s.url}


def from_public_dict(d: dict) -> Source:
    return Source(name=str(d.get("name") or ""), kind=str(d.get("kind") or "rss"), url=str(d.get("url") or ""))


def merge_sources(defaults: Iterable[Source], custom_urls: list[str] | None) -> list[Source]:
    out = list(defaults)
    for u in (custom_urls or []):
        u = (u or "").strip()
        if not u:
            continue
        out.append(Source(name=f"Custom: {u}", kind="rss", url=u))
    return out
