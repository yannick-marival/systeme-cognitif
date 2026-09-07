import json
from pathlib import Path

from agents.opportunity_validation import MIN_MEMBERS_FOR_VERDICT, validate

ROOT = Path(__file__).parent.parent


def load_articles():
    return {a["id"]: a for a in json.loads((ROOT / "memory" / "articles.json").read_text(encoding="utf-8"))}


def _evidence(article_ids):
    return [{"source_article_id": aid} for aid in article_ids]


def test_coherent_cluster_is_validated_with_a_readable_core():
    """The real manual-financial-reporting cluster: core terms measured at
    {automat, excel, financial, report}, mean coverage 75%."""
    lookup = load_articles()
    result = validate("c1", _evidence(["a01", "a02", "a03", "a04", "a05", "a06", "a15", "a16"]), lookup)

    assert result.verdict == "COHERENT"
    assert "report" in result.core_terms
    assert "financial" in result.core_terms
    assert result.mean_coverage >= 0.5


def test_lexical_trap_cluster_is_rejected_as_incoherent():
    """Seed/DeepSeek/Vomit/Huzzah/TigerBeetle share only generic AI words --
    measured core is empty. This is the case the Quality Gate alone could
    never catch: it counts evidence, it does not read it."""
    lookup = load_articles()
    result = validate("c2", _evidence(["a07", "a08", "a09", "a10", "a11"]), lookup)

    assert result.verdict == "INCOHERENT"
    assert result.core_terms == []
    assert result.problem_statement is None


def test_drifted_member_is_named_as_an_outlier_not_silently_kept():
    """a20 (invoice reconciliation) inside the financial-reporting cluster:
    the cluster keeps its core, but the intruder must be named."""
    lookup = load_articles()
    result = validate("c3", _evidence(["a01", "a02", "a03", "a04", "a05", "a06", "a15", "a16", "a20"]), lookup)

    assert result.verdict == "AMBIGU"
    assert "a20" in result.outliers


def test_too_few_members_returns_indeterminable_not_a_verdict():
    """Below 3 members the core-term measure degenerates -- the system must
    say it does not know rather than guess (brief section 18)."""
    lookup = load_articles()
    result = validate("c4", _evidence(["a10", "a17"]), lookup)

    assert result.verdict == "INDETERMINABLE"
    assert len(_evidence(["a10", "a17"])) < MIN_MEMBERS_FOR_VERDICT
    assert any("fiable" in r for r in result.reasons)


def test_problem_statement_is_extractive_and_traceable():
    """The statement must be a real sentence from a real source article --
    never generated text."""
    lookup = load_articles()
    result = validate("c5", _evidence(["a01", "a02", "a04", "a05", "a06"]), lookup)

    assert result.problem_statement
    assert result.problem_statement_source_id in lookup
    source = lookup[result.problem_statement_source_id]
    blob = f"{source['title']}. {source['text']}"
    assert result.problem_statement in blob, "statement must appear verbatim in its source article"


def test_audience_is_extracted_or_declared_unknown_never_invented():
    lookup = load_articles()
    result = validate("c6", _evidence(["a01", "a02", "a04", "a05", "a06"]), lookup)

    if result.audience_confidence == "unknown":
        assert result.audience_terms == []
        assert "audience concernee" in result.unknowns
    else:
        # every extracted term must literally appear in the evidence
        blob = " ".join(
            f"{lookup[a]['title']} {lookup[a]['text']}".lower()
            for a in ["a01", "a02", "a04", "a05", "a06"]
        )
        for term in result.audience_terms:
            assert term in blob


def test_structural_unknowns_are_always_declared():
    """A high coherence verdict must never imply the business questions
    were answered -- they belong to a later layer."""
    lookup = load_articles()
    result = validate("c7", _evidence(["a01", "a02", "a03", "a04", "a05", "a06", "a15", "a16"]), lookup)

    assert "modele economique" in result.unknowns
    assert "taille du marche" in result.unknowns


def test_empty_evidence_is_indeterminable():
    result = validate("c8", [], {})
    assert result.verdict == "INDETERMINABLE"
    assert result.problem_statement is None


def test_pair_density_is_reported_but_not_the_verdict_criterion():
    """Measured: the coherent demo cluster has only 54% density. Density
    must be reported for transparency, never used to reject on its own."""
    lookup = load_articles()
    result = validate("c9", _evidence(["a01", "a02", "a03", "a04", "a05", "a06", "a15", "a16"]), lookup)

    assert result.pair_density < 0.7
    assert result.verdict == "COHERENT"


def test_validation_catches_what_the_quality_gate_structurally_cannot():
    """THE reason this module exists, verified end to end.

    Five unrelated articles (the AI lexical trap) spread across five
    platforms: the Quality Gate sees 5 pieces of evidence, 5 independent
    sources, 5 platforms and returns a RETAINED status -- it counts
    evidence, it does not read it. Without Validation, this false cluster
    would be presented to the human as a real opportunity.
    """
    from agents.evidence_quality_gate import evaluate

    lookup = load_articles()
    unrelated = ["a07", "a08", "a09", "a10", "a11"]
    platforms = ["reddit", "forum", "github", "stackoverflow", "customer_review"]
    evidence = [
        {
            "source_article_id": aid, "platform": platform, "family_id": aid,
            "date": "2026-08-20", "source_quality": 0.85, "source_type": "direct",
            "relevance_score": 1.0, "evidence_type": "DOULEUR",
        }
        for aid, platform in zip(unrelated, platforms)
    ]

    gate = evaluate("fake_cluster", evidence)
    assert gate.status not in ("A_SURVEILLER", "BRUIT", "REJETEE"), \
        "precondition: the Quality Gate must let this through on counts alone"

    assert validate("fake_cluster", evidence, lookup).verdict == "INCOHERENT"


def test_to_dict_exposes_the_agreed_contract():
    lookup = load_articles()
    payload = validate("c10", _evidence(["a01", "a02", "a06"]), lookup).to_dict()

    assert set(payload) == {"cluster_id", "verdict", "coherence", "problem", "audience", "unknowns", "reasons"}
    assert set(payload["coherence"]) == {
        "core_terms", "mean_coverage", "coverage_by_article", "outliers", "pair_density",
    }
    assert payload["problem"]["extraction_method"] == "extractive"
