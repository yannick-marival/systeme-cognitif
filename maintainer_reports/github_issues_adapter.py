"""GitHub Issues adapter with author extraction.

This module does NOT modify the frozen collectors (base.py, github_collector.py)
from Phase 4.6-B3. It calls the GitHub API directly to extract user.login.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Load .env using project's env loader
sys.path.insert(0, str(Path(__file__).parent.parent))
from agents.collectors.env import load_dotenv
load_dotenv()


class GitHubAPIError(RuntimeError):
    """GitHub API request failed."""


def fetch_issues(
    repo: str,
    days_back: int = 180,
    limit: int = 100,
    timeout: float = 10.0,
    github_token: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch recent open issues from a GitHub repository.

    Args:
        repo: Repository in "owner/repo" format
        days_back: How many days back to search
        limit: Maximum number of issues to fetch
        timeout: Request timeout in seconds
        github_token: GitHub token (overrides GITHUB_TOKEN env var)

    Returns:
        List of issue dicts with keys: id, author, title, body, url, created_at, number

    Raises:
        GitHubAPIError: If API request fails
    """
    # Read token from environment if not provided
    token = github_token or os.environ.get("GITHUB_TOKEN")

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

    # Add authentication if token available
    if token:
        headers["Authorization"] = f"token {token}"

    request = urllib.request.Request(url, headers=headers)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            # Log rate limit info
            rate_limit_remaining = response.headers.get("X-RateLimit-Remaining")
            rate_limit_reset = response.headers.get("X-RateLimit-Reset")

            if rate_limit_remaining is not None:
                print(f"GitHub API rate limit: {rate_limit_remaining} requests remaining", end="")
                if rate_limit_reset:
                    reset_time = datetime.fromtimestamp(int(rate_limit_reset), tz=timezone.utc)
                    print(f" (resets at {reset_time.strftime('%H:%M UTC')})")
                else:
                    print()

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


def get_repo_stats(repo: str, github_token: str | None = None) -> dict[str, Any]:
    """Get repository statistics from GitHub API.

    Args:
        repo: Repository in "owner/repo" format
        github_token: GitHub token (overrides GITHUB_TOKEN env var)

    Returns:
        Dict with: open_issues_count, recent_activity_date, sample_authors

    Raises:
        GitHubAPIError: If API request fails
    """
    token = github_token or os.environ.get("GITHUB_TOKEN")

    # Get repo info
    repo_url = f"https://api.github.com/repos/{repo}"
    headers = {
        "User-Agent": "systeme-cognitif-maintainer-report/0.1",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"token {token}"

    request = urllib.request.Request(repo_url, headers=headers)

    try:
        with urllib.request.urlopen(request, timeout=10.0) as response:
            rate_limit_remaining = response.headers.get("X-RateLimit-Remaining")
            if rate_limit_remaining is not None:
                print(f"  [Rate limit: {rate_limit_remaining} remaining]", end=" ")

            repo_data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        raise GitHubAPIError(f"Failed to fetch repo stats for {repo}: {exc}") from exc

    open_issues = repo_data.get("open_issues_count", 0)

    # Get recent issues to check activity and authors
    issues_url = f"https://api.github.com/repos/{repo}/issues?state=open&sort=updated&direction=desc&per_page=30"
    request = urllib.request.Request(issues_url, headers=headers)

    try:
        with urllib.request.urlopen(request, timeout=10.0) as response:
            issues_data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        raise GitHubAPIError(f"Failed to fetch issues for {repo}: {exc}") from exc

    # Find most recent activity
    recent_activity = None
    authors = set()
    owner = repo.split("/")[0]

    for issue in issues_data:
        # Skip pull requests
        if "pull_request" in issue:
            continue

        # Track activity date
        updated_at = issue.get("updated_at", "")
        if updated_at and (recent_activity is None or updated_at > recent_activity):
            recent_activity = updated_at

        # Track authors (excluding bots and owner)
        user = issue.get("user", {})
        if isinstance(user, dict):
            login = user.get("login")
            if login and not login.endswith("[bot]") and login.lower() != owner.lower():
                authors.add(login)

    return {
        "open_issues_count": open_issues,
        "recent_activity_date": recent_activity[:10] if recent_activity else None,
        "sample_third_party_authors": len(authors),
        "total_sample_issues": len([i for i in issues_data if "pull_request" not in i]),
    }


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
