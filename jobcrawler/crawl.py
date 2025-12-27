from __future__ import annotations

import email.utils
import json
import traceback
from dataclasses import dataclass
from typing import Any, Iterable

import feedparser

from . import db as dbmod
from .extract import extract_text_from_html, guess_title_from_html
from .fetch import fetch_text
from .match import score_text
from .profile import Profile
from .sources import Source


@dataclass(frozen=True)
class CrawlStats:
    sources: int
    items_seen: int
    jobs_upserted: int
    jobs_scored_ge_min: int
    errors: int


def _parse_posted_at(entry: dict[str, Any]) -> str | None:
    # Try common RSS fields
    for k in ("published", "updated", "pubDate"):
        v = entry.get(k)
        if v:
            return str(v)
    # Some feeds use published_parsed
    pp = entry.get("published_parsed") or entry.get("updated_parsed")
    if pp:
        try:
            # Convert struct_time -> RFC2822
            return email.utils.formatdate(email.utils.mktime_tz(pp))
        except Exception:
            return None
    return None


def _entry_link(entry: dict[str, Any]) -> str | None:
    link = entry.get("link")
    if link:
        return str(link).strip()
    links = entry.get("links") or []
    for l in links:
        href = (l or {}).get("href")
        if href:
            return str(href).strip()
    return None


def _entry_summary(entry: dict[str, Any]) -> str | None:
    s = entry.get("summary") or entry.get("description")
    if s:
        return str(s)
    return None


def iter_rss_items(
    source: Source,
    *,
    timeout_seconds: int,
    user_agent: str,
    max_items: int,
) -> Iterable[dict[str, Any]]:
    # fetch feed ourselves to control UA/robots
    fr = fetch_text(source.url, timeout_seconds=timeout_seconds, user_agent=user_agent, sleep_seconds=0.0)
    if not fr.text:
        return []
    feed = feedparser.parse(fr.text)
    entries = list(feed.entries or [])[: max(0, int(max_items))]
    return entries


def crawl_sources(
    *,
    conn,
    profile: Profile,
    crawl_id: int,
    sources: list[Source],
) -> CrawlStats:
    items_seen = 0
    jobs_upserted = 0
    jobs_scored_ge_min = 0
    errors = 0

    for source in sources:
        try:
            entries = iter_rss_items(
                source,
                timeout_seconds=profile.http_timeout_seconds,
                user_agent=profile.user_agent,
                max_items=profile.max_items_per_source,
            )
            for entry in entries:
                items_seen += 1

                url = _entry_link(entry)
                if not url:
                    continue

                title = (entry.get("title") or "").strip() or None
                posted_at = _parse_posted_at(entry)
                summary = _entry_summary(entry)
                content = None
                canonical_url = None

                if profile.fetch_job_pages:
                    fetched = fetch_text(
                        url,
                        timeout_seconds=profile.http_timeout_seconds,
                        user_agent=profile.user_agent,
                        sleep_seconds=0.15,
                    )
                    canonical_url = fetched.url if fetched.url and fetched.url != url else None
                    if fetched.text:
                        content = extract_text_from_html(fetched.text)
                        # Improve title if missing/garbage
                        if not title:
                            title = guess_title_from_html(fetched.text)

                match = score_text(profile, title=title, summary=summary, content=content)

                dbmod.upsert_job(
                    conn,
                    url=url,
                    canonical_url=canonical_url,
                    title=title,
                    company=None,
                    location=None,
                    remote=match.is_remote,
                    source=source.name,
                    posted_at=posted_at,
                    summary=summary,
                    content=content,
                    score=match.score,
                    matched_keywords=match.matched_keywords,
                )
                jobs_upserted += 1
                if match.score >= profile.min_score:
                    jobs_scored_ge_min += 1

        except Exception:
            errors += 1
            # record best-effort error into crawl stats (but don't crash whole run)
            conn.execute(
                "UPDATE crawls SET stats_json = ? WHERE id = ?",
                (
                    json.dumps({"error": f"source={source.name}\n{traceback.format_exc()}"}),
                    crawl_id,
                ),
            )
            conn.commit()

    return CrawlStats(
        sources=len(sources),
        items_seen=items_seen,
        jobs_upserted=jobs_upserted,
        jobs_scored_ge_min=jobs_scored_ge_min,
        errors=errors,
    )
