"""Reddit collector -- public JSON listing endpoint, no authentication.

Reddit aggressively blocks requests without a browser-like session
depending on network/IP (a plain User-Agent is often not enough,
regardless of how descriptive it is) -- from this project's own dev
environment it currently returns 403. The collector is still worth
having: it may work fine from the machine actually running this in
production, and either way it must fail as a clean CollectorError rather
than crash the whole collection run. See README for the honest status.
"""
from __future__ import annotations

from agents.collectors.base import fetch_json, normalize_article

USER_AGENT = "systeme-cognitif-collector/0.1 by educational-project"


def collect(subreddit: str, limit: int = 15, listing: str = "new") -> list[dict]:
    url = f"https://www.reddit.com/r/{subreddit}/{listing}.json?limit={limit}"
    payload = fetch_json(url, headers={"User-Agent": USER_AGENT})

    articles = []
    for child in payload.get("data", {}).get("children", []):
        post = child.get("data") or {}
        if not post:
            continue
        permalink = post.get("permalink")
        url_ = f"https://www.reddit.com{permalink}" if permalink else post.get("url", "")
        articles.append(normalize_article(
            platform="reddit",
            external_id=post.get("id") or post.get("name") or url_,
            title=post.get("title", ""),
            url=url_,
            text=post.get("selftext", ""),
            timestamp=post.get("created_utc"),
            origin=f"reddit:r/{post.get('subreddit') or subreddit}",
        ))
    return articles
