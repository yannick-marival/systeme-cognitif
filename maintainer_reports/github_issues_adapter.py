"""GitHub Issues adapter with author extraction.

This module does NOT modify the frozen collectors (base.py, github_collector.py)
from Phase 4.6-B3. It calls the GitHub API directly to extract user.login.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any


class GitHubAPIError(RuntimeError):
    """GitHub API request failed."""


def fetch_issues(
    repo: str,
    days_back: int = 180,
    limit: int = 100,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    """Fetch recent open issues from a GitHub repository.

    Args:
        repo: Repository in "owner/repo" format
        days_back: How many days back to search
        limit: Maximum number of issues to fetch
        timeout: Request timeout in seconds

    Returns:
        List of issue dicts with keys: id, author, title, body, url, created_at, number

    Raises:
        GitHubAPIError: If API request fails
    """
    cutoff_date = (datetime.now(timezone.utc) - timedelta(days=days_back)).strftime("%Y-%m-%d")
    query = f"is:issue state:open repo:{repo} created:>{cutoff_date}"

    params = urllib.parse.urlencode({
        "q": query,
        "sort": "created",
        "order": "desc",
        "per_page": min(limit, 100),
    })

    url = f"https://api.github.com/search/issues?{params}"
    headers = {
        "User-Agent": "systeme-cognitif-maintainer-report/0.1",
        "Accept": "application/vnd.github+json",
    }

    request = urllib.request.Request(url, headers=headers)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        raise GitHubAPIError(f"GitHub API request failed: {exc}") from exc

    if not isinstance(data, dict) or "items" not in data:
        raise GitHubAPIError("GitHub API response missing 'items'")

    issues = []
    for item in data["items"]:
        # Extract user.login (the stable GitHub username)
        user = item.get("user", {})
        author = user.get("login") if isinstance(user, dict) else None

        issues.append({
            "id": str(item.get("id", "")),
            "number": item.get("number"),
            "author": author,
            "title": item.get("title", ""),
            "body": item.get("body") or "",
            "url": item.get("html_url", ""),
            "created_at": item.get("created_at", ""),
        })

    return issues[:limit]


def should_exclude_author(author: str | None, repo_owner: str) -> bool:
    """Check if author should be excluded from report.

    Exclusions:
    - Bots (username ends with "[bot]")
    - Repository owner (their requests are not user demand)
    - Missing author (None or empty string)

    Args:
        author: GitHub login
        repo_owner: Owner extracted from "owner/repo"

    Returns:
        True if author should be excluded
    """
    if not author:
        return True
    if author.endswith("[bot]"):
        return True
    if author.lower() == repo_owner.lower():
        return True
    return False
