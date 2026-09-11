from datetime import date

from agents.evidence_quality_gate import evaluate


def _evidence(source_id, platform, evidence_type, relevance_score=0.5, family_id=None, date_="2026-08-01", source_type="independent"):
    return {
        "source_article_id": source_id,
        "platform": platform,
        "evidence_type": evidence_type,
        "relevance_score": relevance_score,
        "family_id": family_id or source_id,
        "date": date_,
        "source_type": source_type,
        "source_quality": 0.8,
    }


def test_no_evidence_means_insufficient():
    assessment = evaluate("c1", [])
    assert assessment.status == "A_SURVEILLER"
    assert assessment.relevant_evidence_count == 0
    assert "preuve" in assessment.reasons[0].lower()


def test_few_evidence_stays_a_surveiller():
    evidence = [
        _evidence("a1", "reddit", "DOULEUR"),
        _evidence("a2", "forum", "BESOIN"),
    ]
    assessment = evaluate("c1", evidence)
    assert assessment.status == "A_SURVEILLER"


def test_duplicate_family_evidence_does_not_count_as_independent():
    # 5 pieces of "evidence" but all derivatives of a single press release.
    evidence = [
        _evidence("a1", "press_release", "BUSINESS", family_id="fam1", source_type="direct"),
        _evidence("a2", "blog", "BUSINESS", family_id="fam1"),
        _evidence("a3", "newsletter", "BUSINESS", family_id="fam1"),
        _evidence("a4", "article", "BUSINESS", family_id="fam1"),
        _evidence("a5", "blog", "BUSINESS", family_id="fam1"),
    ]
    assessment = evaluate("c1", evidence)
    assert assessment.independent_evidence_count == 1
    assert assessment.status == "A_SURVEILLER"
    assert any("indépendante" in r for r in assessment.reasons)


def test_strong_independent_multiplatform_commercial_evidence_is_retained():
    evidence = [
        _evidence("a1", "reddit", "DOULEUR", family_id="fam1", source_type="direct"),
        _evidence("a2", "forum", "BESOIN", family_id="fam2"),
        _evidence("a3", "github", "AUTOMATISATION", family_id="fam3"),
        _evidence("a4", "hackernews", "COMMERCIALE", family_id="fam4"),
        _evidence("a5", "stackoverflow", "DOULEUR", family_id="fam5"),
    ]
    assessment = evaluate("c1", evidence, today=date(2026, 8, 15))
    assert assessment.status in {"CORROBOREE", "OPPORTUNITE_FORTE"}
    assert assessment.independent_evidence_count == 5
    assert assessment.platform_count == 5


def test_scores_are_decomposable():
    evidence = [_evidence("a1", "reddit", "DOULEUR", source_type="direct")]
    assessment = evaluate("c1", evidence)
    for key in ("PAIN", "DEMAND", "COMMERCIAL", "EVIDENCE", "INDEPENDENCE", "SOURCE_QUALITY", "FRESHNESS", "OPPORTUNITY"):
        assert key in assessment.scores


def test_single_platform_is_not_enough_even_with_many_evidence():
    evidence = [
        _evidence(f"a{i}", "reddit", "DOULEUR", family_id=f"fam{i}")
        for i in range(5)
    ]
    assessment = evaluate("c1", evidence)
    assert assessment.status == "A_SURVEILLER"
    assert assessment.platform_count == 1
