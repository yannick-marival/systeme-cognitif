"""Problem Clustering (brief section 13 / Phase 3).

Without clustering, N articles describing the same real problem in
different words produce N separate "opportunities" -- exactly the
noisy, redundant output the whole system exists to avoid (brief
section 33: less information, more signal).

This module groups opportunity candidates that are relevant to *each
other* (using the same content-word relevance test as the Evidence
Engine -- never raw category keywords) into a single problem cluster,
so the Quality Gate judges one corroborated problem instead of many
fragments of the same problem.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from agents.evidence_engine import (
    MIN_RELEVANCE,
    MIN_SHARED_CONTENT_WORDS,
    build_source_families,
    gather_evidence,
    relevance,
)
from agents.opportunity_engine import OpportunitySignal


@dataclass
class ProblemCluster:
    cluster_id: str
    member_article_ids: list[str]
    representative_article_id: str
    matched_categories: dict[str, list[str]]

    def to_dict(self) -> dict:
        return {
            "cluster_id": self.cluster_id,
            "member_article_ids": self.member_article_ids,
            "representative_article_id": self.representative_article_id,
            "matched_categories": self.matched_categories,
            "size": len(self.member_article_ids),
        }


def cluster_candidates(candidates: list[OpportunitySignal], articles: list[dict]) -> list[ProblemCluster]:
    """Group candidates whose articles are mutually relevant (shared
    content words, not shared category keywords) into problem clusters.
    A candidate with no relevant peer becomes a singleton cluster of one --
    that is a valid outcome, not a failure to cluster."""
    lookup = {a["id"]: a for a in articles}
    candidate_ids = [c.article_id for c in candidates]

    parent = {cid: cid for cid in candidate_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    for i, a_id in enumerate(candidate_ids):
        for b_id in candidate_ids[i + 1:]:
            score, shared = relevance(lookup[a_id], lookup[b_id])
            if score >= MIN_RELEVANCE and len(shared) >= MIN_SHARED_CONTENT_WORDS:
                union(a_id, b_id)

    groups: dict[str, list[str]] = defaultdict(list)
    for cid in candidate_ids:
        groups[find(cid)].append(cid)

    candidates_by_id = {c.article_id: c for c in candidates}
    clusters: list[ProblemCluster] = []
    for i, members in enumerate(sorted(groups.values(), key=lambda m: sorted(m)), start=1):
        members = sorted(members)
        representative = max(
            members,
            key=lambda mid: (candidates_by_id[mid].opportunity_signal_score, mid),
        )
        categories: dict[str, set] = defaultdict(set)
        for mid in members:
            for cat, keywords in candidates_by_id[mid].matched_categories.items():
                categories[cat].update(keywords)

        clusters.append(ProblemCluster(
            cluster_id=f"cluster_{i:04d}",
            member_article_ids=members,
            representative_article_id=representative,
            matched_categories={k: sorted(v) for k, v in categories.items()},
        ))

    return clusters


def gather_cluster_evidence(cluster: ProblemCluster, articles: list[dict],
                             families: dict[str, str] | None = None) -> list[dict]:
    """Union the evidence found for every member of a cluster, deduplicated
    by source article. A cluster member is always "direct" evidence of its
    own cluster; everything else keeps the strongest relevance found."""
    if families is None:
        families = build_source_families(articles)
    lookup = {a["id"]: a for a in articles}
    member_ids = set(cluster.member_article_ids)

    merged: dict[str, dict] = {}
    for member_id in cluster.member_article_ids:
        for e in gather_evidence(lookup[member_id], articles, families):
            d = e.to_dict()
            d["candidate_article_id"] = cluster.cluster_id
            key = d["source_article_id"]
            is_member = key in member_ids
            if is_member:
                d["source_type"] = "direct"

            existing = merged.get(key)
            if existing is None or is_member or d["relevance_score"] > existing["relevance_score"]:
                merged[key] = d

    return list(merged.values())
