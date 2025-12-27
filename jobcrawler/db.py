from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator


DEFAULT_DB_PATH = os.getenv("JOBCRAWLER_DB_PATH", "/workspace/data/jobs.db")


def _dict_factory(cursor: sqlite3.Cursor, row: tuple[Any, ...]) -> dict[str, Any]:
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


def ensure_parent_dir(path: str) -> None:
    Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def connect(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    ensure_parent_dir(db_path)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = _dict_factory
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS crawls (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          started_at INTEGER NOT NULL,
          finished_at INTEGER,
          status TEXT NOT NULL,
          profile_name TEXT NOT NULL,
          sources_json TEXT NOT NULL,
          stats_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS jobs (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          url TEXT NOT NULL UNIQUE,
          canonical_url TEXT,
          title TEXT,
          company TEXT,
          location TEXT,
          remote INTEGER NOT NULL DEFAULT 0,
          source TEXT,
          posted_at TEXT,
          summary TEXT,
          content TEXT,
          score REAL NOT NULL DEFAULT 0,
          matched_keywords_json TEXT NOT NULL DEFAULT '[]',
          created_at INTEGER NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(score);
        CREATE INDEX IF NOT EXISTS idx_jobs_source ON jobs(source);
        CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at);
        """
    )
    conn.commit()


@contextmanager
def db(db_path: str = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        init_db(conn)
        yield conn
    finally:
        conn.close()


def now_ts() -> int:
    return int(time.time())


@dataclass(frozen=True)
class CrawlRow:
    id: int
    started_at: int
    finished_at: int | None
    status: str
    profile_name: str
    sources: list[dict[str, Any]]
    stats: dict[str, Any]


def create_crawl(
    conn: sqlite3.Connection,
    *,
    profile_name: str,
    sources: list[dict[str, Any]],
) -> int:
    cur = conn.execute(
        """
        INSERT INTO crawls (started_at, finished_at, status, profile_name, sources_json, stats_json)
        VALUES (?, NULL, 'running', ?, ?, ?)
        """,
        (now_ts(), profile_name, json.dumps(sources), json.dumps({})),
    )
    conn.commit()
    return int(cur.lastrowid)


def finish_crawl(conn: sqlite3.Connection, *, crawl_id: int, status: str, stats: dict[str, Any]) -> None:
    conn.execute(
        """
        UPDATE crawls
        SET finished_at = ?, status = ?, stats_json = ?
        WHERE id = ?
        """,
        (now_ts(), status, json.dumps(stats), crawl_id),
    )
    conn.commit()


def get_latest_crawl(conn: sqlite3.Connection) -> CrawlRow | None:
    row = conn.execute("SELECT * FROM crawls ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    return CrawlRow(
        id=row["id"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        status=row["status"],
        profile_name=row["profile_name"],
        sources=json.loads(row["sources_json"] or "[]"),
        stats=json.loads(row["stats_json"] or "{}"),
    )


def upsert_job(
    conn: sqlite3.Connection,
    *,
    url: str,
    canonical_url: str | None,
    title: str | None,
    company: str | None,
    location: str | None,
    remote: bool,
    source: str | None,
    posted_at: str | None,
    summary: str | None,
    content: str | None,
    score: float,
    matched_keywords: list[str],
) -> None:
    conn.execute(
        """
        INSERT INTO jobs (
          url, canonical_url, title, company, location, remote,
          source, posted_at, summary, content,
          score, matched_keywords_json, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(url) DO UPDATE SET
          canonical_url = excluded.canonical_url,
          title = COALESCE(excluded.title, jobs.title),
          company = COALESCE(excluded.company, jobs.company),
          location = COALESCE(excluded.location, jobs.location),
          remote = excluded.remote,
          source = COALESCE(excluded.source, jobs.source),
          posted_at = COALESCE(excluded.posted_at, jobs.posted_at),
          summary = COALESCE(excluded.summary, jobs.summary),
          content = COALESCE(excluded.content, jobs.content),
          score = MAX(excluded.score, jobs.score),
          matched_keywords_json = excluded.matched_keywords_json
        """,
        (
            url,
            canonical_url,
            title,
            company,
            location,
            1 if remote else 0,
            source,
            posted_at,
            summary,
            content,
            float(score),
            json.dumps(sorted(set(matched_keywords))),
            now_ts(),
        ),
    )
    conn.commit()


def list_jobs(
    conn: sqlite3.Connection,
    *,
    q: str | None = None,
    min_score: float | None = None,
    source: str | None = None,
    remote: bool | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []

    if q:
        where.append(
            "(COALESCE(title,'') LIKE ? OR COALESCE(company,'') LIKE ? OR COALESCE(summary,'') LIKE ? OR COALESCE(content,'') LIKE ?)"
        )
        like = f"%{q}%"
        params.extend([like, like, like, like])
    if min_score is not None:
        where.append("score >= ?")
        params.append(float(min_score))
    if source:
        where.append("source = ?")
        params.append(source)
    if remote is not None:
        where.append("remote = ?")
        params.append(1 if remote else 0)

    sql = "SELECT * FROM jobs"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY score DESC, created_at DESC LIMIT ? OFFSET ?"
    params.extend([int(limit), int(offset)])

    return list(conn.execute(sql, params).fetchall())


def get_job(conn: sqlite3.Connection, job_id: int) -> dict[str, Any] | None:
    return conn.execute("SELECT * FROM jobs WHERE id = ?", (int(job_id),)).fetchone()


def distinct_sources(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT DISTINCT source FROM jobs WHERE source IS NOT NULL ORDER BY source").fetchall()
    return [r["source"] for r in rows if r.get("source")]
