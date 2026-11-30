"""無料検索API(Tavily)+ URL 実在確認。"""
import os

import httpx


def tavily(query: str, n: int = 4) -> list[dict]:
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        return []
    try:
        r = httpx.post("https://api.tavily.com/search", timeout=15,
                       json={"api_key": key, "query": query, "max_results": n})
        r.raise_for_status()
        return [{"title": x["title"], "url": x["url"], "snippet": x.get("content", "")}
                for x in r.json().get("results", [])]
    except Exception:
        return []


def url_exists(url: str) -> bool:
    if os.getenv("VERIFY_URLS", "1") != "1":
        return True
    try:
        r = httpx.head(url, timeout=5, follow_redirects=True)
        if r.status_code in (403, 405):
            r = httpx.get(url, timeout=5, follow_redirects=True)
        return r.status_code < 400
    except Exception:
        return False
