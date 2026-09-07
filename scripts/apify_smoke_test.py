"""Manual Apify smoke test -- NOT part of the pytest suite.

Deliberately outside tests/ so `pytest` never triggers a real, billable
Apify run. Run it by hand when you want to check the integration against
the live API:

    APIFY_API_TOKEN=... python3 scripts/apify_smoke_test.py https://example-forum.com

It prints the normalized articles so you can confirm the Actor's real
output maps correctly -- the one thing that cannot be verified without a
paid run.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.collectors.apify_collector import DEFAULT_ACTOR_ID, collect  # noqa: E402
from agents.collectors.base import CollectorError  # noqa: E402
from agents.collectors.env import load_dotenv  # noqa: E402


def main() -> int:
    load_dotenv()
    start_url = sys.argv[1] if len(sys.argv) > 1 else "https://news.ycombinator.com"
    actor_input = {
        "startUrls": [{"url": start_url}],
        "maxCrawlPages": 3,
        "maxCrawlDepth": 1,
    }

    print("actor : {}".format(DEFAULT_ACTOR_ID))
    print("url   : {}".format(start_url))
    try:
        articles = collect(actor_input=actor_input, limit=3)
    except CollectorError as exc:
        print("ECHEC : {}".format(exc))
        return 1

    print("{} article(s) normalise(s)".format(len(articles)))
    for article in articles:
        print("-" * 60)
        print("  id      :", article["id"])
        print("  source  :", article["source"], "| platform:", article["platform"])
        print("  origin  :", article["origin"])
        print("  title   :", (article["title"] or "(absent)")[:70])
        print("  date    :", article["date"])
        print("  text    :", (article["text"] or "(absent)")[:100])
        print("  provenance:", article.get("provenance"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
