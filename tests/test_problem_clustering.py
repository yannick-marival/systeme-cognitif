import json
from pathlib import Path

from agents.evidence_engine import build_source_families
from agents.opportunity_engine import detect_candidates
from agents.problem_clustering import cluster_candidates, gather_cluster_evidence

ROOT = Path(__file__).parent.parent


def load_articles():
    return json.loads((ROOT / "memory" / "articles.json").read_text(encoding="utf-8"))


def _cluster_containing(clusters, article_id):
    for cluster in clusters:
        if article_id in cluster.member_article_ids:
            return cluster
    raise AssertionError(f"{article_id} is not a member of any cluster")


def test_genuine_financial_reporting_articles_share_one_cluster():
    articles = load_articles()
    candidates = detect_candidates(articles)
    clusters = cluster_candidates(candidates, articles)

    cluster = _cluster_containing(clusters, "a01")
    # a01/a02/a06 describe the same manual-reporting pain in different words.
    assert {"a01", "a02", "a06"}.issubset(set(cluster.member_article_ids))
    assert len(cluster.member_article_ids) >= 3


def test_lexical_trap_articles_do_not_join_the_real_cluster():
    articles = load_articles()
    candidates = detect_candidates(articles)
    clusters = cluster_candidates(candidates, articles)

    real_cluster = _cluster_containing(clusters, "a01")
    trap_ids = {"a07", "a08", "a09", "a10", "a11"}
    assert trap_ids.isdisjoint(set(real_cluster.member_article_ids))


def test_trap_articles_stay_singleton_or_separate_from_each_other():
    articles = load_articles()
    candidates = detect_candidates(articles)
    clusters = cluster_candidates(candidates, articles)

    trap_ids = {"a07", "a08", "a09", "a10", "a11"}
    present_trap_ids = trap_ids & {c.article_id for c in candidates}
    for trap_id in present_trap_ids:
        cluster = _cluster_containing(clusters, trap_id)
        # None of the other lexical-trap articles should be in the same cluster.
        assert (trap_ids - {trap_id}).isdisjoint(set(cluster.member_article_ids))


def test_representative_is_a_real_member():
    articles = load_articles()
    candidates = detect_candidates(articles)
    clusters = cluster_candidates(candidates, articles)
    for cluster in clusters:
        assert cluster.representative_article_id in cluster.member_article_ids


def test_cluster_evidence_marks_every_member_as_direct():
    articles = load_articles()
    candidates = detect_candidates(articles)
    clusters = cluster_candidates(candidates, articles)
    families = build_source_families(articles)

    real_cluster = _cluster_containing(clusters, "a01")
    evidence = gather_cluster_evidence(real_cluster, articles, families)
    by_source = {e["source_article_id"]: e for e in evidence}
    for member_id in real_cluster.member_article_ids:
        assert by_source[member_id]["source_type"] == "direct"


def test_invoice_reconciliation_is_a_distinct_problem_from_financial_reporting():
    """a20 (manual invoice reconciliation) is a real but DIFFERENT pain
    point from a01's cluster (manual financial reporting). Both mention a
    team doing a repetitive monthly process, but that operational vocabulary
    must not be enough to merge two distinct problems."""
    articles = load_articles()
    candidates = detect_candidates(articles)
    clusters = cluster_candidates(candidates, articles)

    reporting_cluster = _cluster_containing(clusters, "a01")
    assert "a20" not in reporting_cluster.member_article_ids


def test_clustering_reduces_redundant_opportunity_count():
    """Without clustering, a01/a02/a04/a05/a06/a15/a16 would each become a
    separate opportunity for the same underlying problem. Clustering must
    collapse them into (much) fewer problem clusters than raw candidates."""
    articles = load_articles()
    candidates = detect_candidates(articles)
    clusters = cluster_candidates(candidates, articles)
    assert len(clusters) < len(candidates)
