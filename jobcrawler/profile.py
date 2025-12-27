from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Profile:
    name: str
    must_have_keywords: list[str]
    nice_to_have_keywords: list[str]
    exclude_keywords: list[str]
    location_keywords: list[str]
    remote_only: bool
    min_score: float
    max_items_per_source: int
    fetch_job_pages: bool
    http_timeout_seconds: int
    user_agent: str


def _as_list(v: Any) -> list[str]:
    if v is None:
        return []
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    # allow comma-separated string
    if isinstance(v, str):
        return [s.strip() for s in v.split(",") if s.strip()]
    return [str(v).strip()]


def load_profile(path: str) -> Profile:
    p = Path(path)
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}

    return Profile(
        name=str(raw.get("name") or p.stem),
        must_have_keywords=_as_list(raw.get("must_have_keywords")),
        nice_to_have_keywords=_as_list(raw.get("nice_to_have_keywords")),
        exclude_keywords=_as_list(raw.get("exclude_keywords")),
        location_keywords=_as_list(raw.get("location_keywords")),
        remote_only=bool(raw.get("remote_only", False)),
        min_score=float(raw.get("min_score", 0.35)),
        max_items_per_source=int(raw.get("max_items_per_source", 150)),
        fetch_job_pages=bool(raw.get("fetch_job_pages", True)),
        http_timeout_seconds=int(raw.get("http_timeout_seconds", 20)),
        user_agent=str(raw.get("user_agent") or "job-search-crawler-dashboard/0.1"),
    )


def dump_profile(profile: Profile) -> str:
    data = {
        "name": profile.name,
        "must_have_keywords": profile.must_have_keywords,
        "nice_to_have_keywords": profile.nice_to_have_keywords,
        "exclude_keywords": profile.exclude_keywords,
        "location_keywords": profile.location_keywords,
        "remote_only": profile.remote_only,
        "min_score": profile.min_score,
        "max_items_per_source": profile.max_items_per_source,
        "fetch_job_pages": profile.fetch_job_pages,
        "http_timeout_seconds": profile.http_timeout_seconds,
        "user_agent": profile.user_agent,
    }
    return yaml.safe_dump(data, sort_keys=False)


def profile_from_yaml_text(text: str) -> Profile:
    raw = yaml.safe_load(text) or {}
    tmp_path = Path("/tmp/profile.yaml")
    tmp_path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
    return load_profile(str(tmp_path))
