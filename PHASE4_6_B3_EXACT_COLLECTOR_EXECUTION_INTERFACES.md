# Phase 4.6-B3 — Exact Collector Execution Interfaces

Manifest SHA-256: `bf4cc789a0d22cbdca421544650c68ef7713e0c76c37a518c4e06548cc258ecd`

This freeze preserves the B2 scientific plan and narrows the broad B1 evidence
to exact collector roots plus their direct local collector dependency closures.

## HACKER_NEWS

- Root: `agents/collectors/hackernews_collector.py`
- Root SHA-256: `dd5b2133a89a340b44953a1f08d2571be064f4eec98af84041df68a132d824bf`
- Functions: `['_feed(feed, limit)', '_origin(url, author)', '_search(query, limit, provenance=None)', "collect(query=None, limit=15, feed='newstories', provenance=None)"]`
- Env vars: `[]`
- URL literals: `['https://github.com/HackerNews/API', 'https://hacker-news.firebaseio.com/v0', 'https://hn.algolia.com/api', 'https://hn.algolia.com/api/v1/search', 'https://news.ycombinator.com/item?id={item_id}', 'https://news.ycombinator.com/item?id={story_id}']`
- Dependency closure:
  - `agents/collectors/base.py` — `92b60f9f98197bf1bd1184ae5ab183e98fa86c9030825c6c7b7eeff631d0c4be`
  - `agents/collectors/hackernews_collector.py` — `dd5b2133a89a340b44953a1f08d2571be064f4eec98af84041df68a132d824bf`

## GITHUB

- Root: `agents/collectors/github_collector.py`
- Root SHA-256: `c52a92479e858a89309570702d4df2eb5cdd06555fe5f3ed77e0fa875b628f73`
- Functions: `['_expand_or_query(query)', '_repo_from_url(html_url)', 'collect(query, limit=15, provenance=None)']`
- Env vars: `[]`
- URL literals: `['https://api.github.com/search/issues?{params}', 'https://docs.github.com/en/rest/search/search#search-issues-and-pull-requests', 'https://github.com/owner/repo/issues/12']`
- Dependency closure:
  - `agents/collectors/base.py` — `92b60f9f98197bf1bd1184ae5ab183e98fa86c9030825c6c7b7eeff631d0c4be`
  - `agents/collectors/github_collector.py` — `c52a92479e858a89309570702d4df2eb5cdd06555fe5f3ed77e0fa875b628f73`

## REDDIT

- Root: `agents/collectors/reddit_collector.py`
- Root SHA-256: `564475451ee05941843b8d68b9e282190fa81cd4a7e4a0022f7bffcdc1f6cbdd`
- Functions: `["collect(subreddit, limit=15, listing='new')"]`
- Env vars: `[]`
- URL literals: `['https://www.reddit.com/r/{subreddit}/{listing}.json?limit={limit}', 'https://www.reddit.com{permalink}']`
- Dependency closure:
  - `agents/collectors/base.py` — `92b60f9f98197bf1bd1184ae5ab183e98fa86c9030825c6c7b7eeff631d0c4be`
  - `agents/collectors/reddit_collector.py` — `564475451ee05941843b8d68b9e282190fa81cd4a7e4a0022f7bffcdc1f6cbdd`
