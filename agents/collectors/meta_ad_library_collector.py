"""Meta Ad Library collector -- official, public Graph API endpoint
(no scraping): https://www.facebook.com/ads/library/ / /ads_archive.

Meta is legally required to publish every active ad running on
Facebook/Instagram through this API -- it exists specifically so anyone
(including competitors, researchers, regulators) can query it. Requires
a free Meta developer app + access token (see README: "Collecteurs ->
Meta Ad Library").

Signal rationale (see README "Phase 8"): an ad that stays active a long
time, or that several advertisers run near-identical variants of, is a
proxy for "this product/angle is converting" -- the same real-world
signal as TikTok's GMV Max pushing a winning affiliate video, or the
"halo effect" pulling sales to other channels. We are not inferring
intent from user complaints here (this is marketing copy, not pain
language), so the Opportunity Engine's pain/need keyword categories do
not apply to this source's candidate-detection step -- only the
downstream evidence/clustering/quality-gate machinery is reused as-is.
"""
from __future__ import annotations

import os
import urllib.parse

from agents.collectors.base import CollectorError, fetch_json, normalize_article

GRAPH_API_VERSION = "v21.0"
BASE_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}/ads_archive"

FIELDS = ",".join([
    "id", "page_id", "page_name",
    "ad_creative_bodies", "ad_creative_link_titles", "ad_creative_link_descriptions",
    "ad_delivery_start_time", "ad_delivery_stop_time", "ad_snapshot_url",
    "publisher_platforms",
])


def _require_token(access_token: str | None) -> str:
    token = access_token or os.environ.get("META_AD_LIBRARY_TOKEN")
    if not token:
        raise CollectorError(
            "no Meta Ad Library access token -- set META_AD_LIBRARY_TOKEN "
            "or pass access_token explicitly (see README)"
        )
    return token


def collect(search_terms: str, countries: list[str] = None, limit: int = 25,
            access_token: str | None = None, provenance: dict | None = None) -> list[dict]:
    """Search the Ad Library for active/recent ads matching `search_terms`
    (Meta requires either search_terms or search_page_ids -- there is no
    "browse everything" mode by design, this is a transparency tool, not
    a general marketplace index)."""
    token = _require_token(access_token)
    countries = countries or ["FR"]

    params = urllib.parse.urlencode({
        "search_terms": search_terms,
        "ad_reached_countries": str(countries).replace("'", '"'),
        "ad_active_status": "ALL",
        "fields": FIELDS,
        "limit": min(limit, 100),
        "access_token": token,
    })
    payload = fetch_json(f"{BASE_URL}?{params}")

    if "error" in payload:
        raise CollectorError(f"Meta Ad Library API error: {payload['error']}")

    articles = []
    for ad in payload.get("data", [])[:limit]:
        bodies = ad.get("ad_creative_bodies") or []
        titles = ad.get("ad_creative_link_titles") or []
        descriptions = ad.get("ad_creative_link_descriptions") or []
        start = ad.get("ad_delivery_start_time") or ""  # "2026-08-01"

        title = (titles[0] if titles else None) or f"{ad.get('page_name', 'Unknown')}: {(bodies[0][:60] if bodies else 'ad')}"
        text = " ".join(bodies + descriptions)

        articles.append(normalize_article(
            platform="meta_ad_library",
            external_id=str(ad.get("id")),
            title=title,
            url=ad.get("ad_snapshot_url", ""),
            text=text,
            date=start[:10] or None,
            # 20 ad variants from one advertiser are one bet, not 20 signals
            origin=f"meta_page:{ad.get('page_id') or ad.get('page_name') or ''}",
            # `search_terms` IS the string sent to the API, unchanged
            provenance=provenance,
        ))
    return articles
