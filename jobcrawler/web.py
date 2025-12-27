from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import db as dbmod
from .crawl import crawl_sources
from .profile import dump_profile, load_profile, profile_from_yaml_text
from .sources import default_sources, merge_sources, to_public_dict


ROOT = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))

PROFILES_DIR = Path("/workspace/profiles")
ACTIVE_PROFILE_PATH = PROFILES_DIR / "active.yaml"
DEFAULT_PROFILE_PATH = PROFILES_DIR / "default.yaml"


def _read_text_if_exists(path: Path) -> str | None:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return None


def load_active_profile_yaml() -> str:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    text = _read_text_if_exists(ACTIVE_PROFILE_PATH)
    if text:
        return text
    text = _read_text_if_exists(DEFAULT_PROFILE_PATH)
    if text:
        return text
    # final fallback
    return """name: default
must_have_keywords: []
nice_to_have_keywords: []
exclude_keywords: []
location_keywords: [remote]
remote_only: true
min_score: 0.35
max_items_per_source: 150
fetch_job_pages: true
http_timeout_seconds: 20
user_agent: "job-search-crawler-dashboard/0.1"
"""


def _parse_custom_urls(text: str | None) -> list[str]:
    if not text:
        return []
    urls: list[str] = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        urls.append(ln)
    return urls


def create_app() -> FastAPI:
    app = FastAPI(title="Job Search Crawler Dashboard")

    static_dir = ROOT / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request) -> Response:
        profile_yaml = load_active_profile_yaml()
        with dbmod.db() as conn:
            latest = dbmod.get_latest_crawl(conn)
            sources = [to_public_dict(s) for s in default_sources()]
        return TEMPLATES.TemplateResponse(
            "index.html",
            {
                "request": request,
                "profile_yaml": profile_yaml,
                "latest": latest,
                "default_sources": sources,
            },
        )

    def _run_crawl_in_background(
        *,
        crawl_id: int,
        profile_yaml_text: str,
        custom_rss_urls: list[str],
    ) -> None:
        profile = profile_from_yaml_text(profile_yaml_text)
        sources = merge_sources(default_sources(), custom_rss_urls)
        with dbmod.db() as conn:
            stats = crawl_sources(conn=conn, profile=profile, crawl_id=crawl_id, sources=sources)
            dbmod.finish_crawl(
                conn,
                crawl_id=crawl_id,
                status="finished" if stats.errors == 0 else "finished_with_errors",
                stats={
                    "sources": stats.sources,
                    "items_seen": stats.items_seen,
                    "jobs_upserted": stats.jobs_upserted,
                    "jobs_scored_ge_min": stats.jobs_scored_ge_min,
                    "errors": stats.errors,
                },
            )

    @app.post("/crawl")
    def start_crawl(
        background: BackgroundTasks,
        profile_yaml: str = Form(...),
        custom_rss_urls: str = Form(""),
    ) -> Response:
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)
        ACTIVE_PROFILE_PATH.write_text(profile_yaml, encoding="utf-8")

        profile = profile_from_yaml_text(profile_yaml)
        sources = merge_sources(default_sources(), _parse_custom_urls(custom_rss_urls))
        with dbmod.db() as conn:
            crawl_id = dbmod.create_crawl(
                conn,
                profile_name=profile.name,
                sources=[to_public_dict(s) for s in sources],
            )

        background.add_task(
            _run_crawl_in_background,
            crawl_id=crawl_id,
            profile_yaml_text=profile_yaml,
            custom_rss_urls=_parse_custom_urls(custom_rss_urls),
        )

        return RedirectResponse(url="/results", status_code=303)

    @app.get("/results", response_class=HTMLResponse)
    def results(
        request: Request,
        q: str | None = None,
        min_score: float | None = None,
        source: str | None = None,
        remote: str | None = None,
    ) -> Response:
        remote_b: bool | None
        if remote is None or remote == "":
            remote_b = None
        elif remote.lower() in ("1", "true", "yes", "on"):
            remote_b = True
        else:
            remote_b = False

        with dbmod.db() as conn:
            latest = dbmod.get_latest_crawl(conn)
            sources = dbmod.distinct_sources(conn)
            jobs = dbmod.list_jobs(
                conn,
                q=q,
                min_score=min_score,
                source=source,
                remote=remote_b,
                limit=250,
                offset=0,
            )

        return TEMPLATES.TemplateResponse(
            "results.html",
            {
                "request": request,
                "latest": latest,
                "jobs": jobs,
                "sources": sources,
                "filters": {"q": q or "", "min_score": min_score, "source": source or "", "remote": remote or ""},
            },
        )

    @app.get("/job/{job_id}", response_class=HTMLResponse)
    def job_detail(request: Request, job_id: int) -> Response:
        with dbmod.db() as conn:
            job = dbmod.get_job(conn, job_id)
        if not job:
            return Response("Not found", status_code=404)
        try:
            job = dict(job)
            job["matched_keywords"] = json.loads(job.get("matched_keywords_json") or "[]")
        except Exception:
            pass
        return TEMPLATES.TemplateResponse("job.html", {"request": request, "job": job})

    @app.get("/export.csv")
    def export_csv(
        q: str | None = None,
        min_score: float | None = None,
        source: str | None = None,
        remote: str | None = None,
    ) -> Response:
        remote_b: bool | None
        if remote is None or remote == "":
            remote_b = None
        elif remote.lower() in ("1", "true", "yes", "on"):
            remote_b = True
        else:
            remote_b = False

        with dbmod.db() as conn:
            jobs = dbmod.list_jobs(conn, q=q, min_score=min_score, source=source, remote=remote_b, limit=5000, offset=0)

        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["score", "title", "source", "posted_at", "remote", "url"])
        for j in jobs:
            w.writerow([j.get("score"), j.get("title"), j.get("source"), j.get("posted_at"), j.get("remote"), j.get("url")])

        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="jobs.csv"'},
        )

    @app.get("/api/status")
    def api_status() -> dict[str, Any]:
        with dbmod.db() as conn:
            latest = dbmod.get_latest_crawl(conn)
        if not latest:
            return {"has_crawl": False}
        return {
            "has_crawl": True,
            "id": latest.id,
            "started_at": latest.started_at,
            "finished_at": latest.finished_at,
            "status": latest.status,
            "profile_name": latest.profile_name,
            "stats": latest.stats,
            "sources": latest.sources,
        }

    return app


app = create_app()

