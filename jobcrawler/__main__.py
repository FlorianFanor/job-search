from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    p = argparse.ArgumentParser(prog="jobcrawler")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", default=8000, type=int)
    p.add_argument("--reload", action="store_true", help="Auto-reload on code changes")
    args = p.parse_args()

    uvicorn.run("jobcrawler.web:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()

