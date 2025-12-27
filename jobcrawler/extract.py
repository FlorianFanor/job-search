from __future__ import annotations

from bs4 import BeautifulSoup


def extract_text_from_html(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")

    # remove noisy elements
    for tag in soup(["script", "style", "noscript", "svg", "canvas", "iframe"]):
        tag.decompose()

    # Prefer main-ish containers when available
    main = soup.find("main")
    root = main if main is not None else soup.body if soup.body is not None else soup

    text = root.get_text(separator="\n")
    # normalize whitespace
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)


def guess_title_from_html(html: str) -> str | None:
    soup = BeautifulSoup(html or "", "html.parser")
    # OpenGraph is often best
    og = soup.find("meta", attrs={"property": "og:title"})
    if og and og.get("content"):
        return str(og["content"]).strip()
    if soup.title and soup.title.string:
        return str(soup.title.string).strip()
    h1 = soup.find("h1")
    if h1:
        t = h1.get_text(" ", strip=True)
        if t:
            return t
    return None
