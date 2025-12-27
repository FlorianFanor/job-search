# Job Search Crawler + Dashboard

This repo contains a lightweight app that:

- **Crawls job sources** (starter set of RSS feeds + optional custom RSS URLs)
- **Scores/matches jobs** against your **job description profile** (YAML keywords)
- Stores results in **SQLite**
- Provides a **web dashboard** to start crawls, browse/filter results, and export CSV

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m jobcrawler --port 8000
```

Then open `http://localhost:8000`.

## Configure your job description

Edit `profiles/default.yaml` (or paste YAML into the dashboard and start a crawl).

Key fields:

- `must_have_keywords`: heavily weighted
- `nice_to_have_keywords`: lighter boosts
- `exclude_keywords`: strong negative penalties
- `remote_only`: if true, non-remote listings get heavily penalized
- `min_score`: used as the default UI threshold (jobs are still stored even if below)

## Notes / limitations

- “Every job on the internet” is not realistically achievable (rate limits, robots.txt, logins, dynamic sites).
  This app is built to be **extensible**: add more RSS feeds (or later, custom scrapers) and tune the profile.
- The crawler is **polite** (best-effort `robots.txt`, basic throttling).
