"""End-to-end pipeline: articles -> candidates -> evidence -> quality gate -> opportunities.

Run with:
    python run_pipeline.py
    python run_pipeline.py --input memory/collected_articles.json
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from pathlib import Path
from typing import Optional

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass  # stdout isn't reconfigurable (e.g. redirected on some platforms) -- non-fatal

from agents.business_analysis import analyse
from agents.business_analysis import render as render_dossier
from agents.evidence_engine import build_source_families
from agents.experiment_validation import plan as build_investigation_plan
from agents.experiment_validation import render as render_plan
from agents.evidence_quality_gate import evaluate
from agents.opportunity_engine import detect_candidates
from agents.business_qualification import qualify
from agents.opportunity_consolidation import consolidate
from agents.ranking_engine import BAND_ORDER, rank_opportunities
from agents.opportunity_object import build_opportunity, explain
from agents.opportunity_validation import validate
from agents.problem_clustering import cluster_candidates, gather_cluster_evidence
from agents.source_reputation import apply_reputation, load_reputation

ROOT = Path(__file__).parent
MEMORY = ROOT / "memory"

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("pipeline")


INSUFFICIENT_STATUSES = ("A_SURVEILLER", "BRUIT", "REJETEE")
INVALID_VERDICTS = ("INCOHERENT", "INDETERMINABLE")


def is_retained(opportunity: dict) -> bool:
    """An opportunity reaches the human only if the evidence is BOTH
    sufficient (Quality Gate) and coherent (Validation Engine). A pile of
    well-corroborated evidence that describes several unrelated things is
    not an opportunity -- it is a clustering error.
    """
    if opportunity["status"] in INSUFFICIENT_STATUSES:
        return False
    validation = opportunity.get("validation")
    if validation and validation["verdict"] in INVALID_VERDICTS:
        return False
    return True


def run(articles_path: Optional[Path] = None) -> list[dict]:
    articles_path = articles_path or (MEMORY / "articles.json")
    articles = json.loads(Path(articles_path).read_text(encoding="utf-8"))
    log.info("[COLLECTOR] %d articles recuperes (%s)", len(articles), articles_path)

    candidates = detect_candidates(articles)
    log.info("[OPPORTUNITY] %d signaux detectes", len(candidates))

    families = build_source_families(articles)
    article_lookup = {a["id"]: a for a in articles}

    clusters = cluster_candidates(candidates, articles)
    log.info("[CLUSTERING] %d signaux regroupes en %d cluster(s) de probleme", len(candidates), len(clusters))

    reputation = load_reputation()
    learned_platforms = sum(1 for entry in reputation.values() if abs(entry.get("adjustment", 0)) > 0)
    log.info("[REPUTATION] %d plateforme(s) avec un ajustement appris (memory/decisions.json)", learned_platforms)

    evidence_by_cluster: dict[str, list[dict]] = {}
    total_evidence = 0
    for cluster in clusters:
        items = gather_cluster_evidence(cluster, articles, families)
        items = apply_reputation(items, reputation)
        evidence_by_cluster[cluster.cluster_id] = items
        total_evidence += len(items)
    log.info("[EVIDENCE] %d preuves recherchees au total", total_evidence)

    opportunities: list[dict] = []
    quality_results: dict[str, dict] = {}
    validation_results: dict[str, dict] = {}
    for cluster in clusters:
        items = evidence_by_cluster[cluster.cluster_id]
        assessment = evaluate(cluster.cluster_id, items)
        validation = validate(cluster.cluster_id, items, article_lookup)
        quality_results[cluster.cluster_id] = assessment.to_dict()
        validation_results[cluster.cluster_id] = validation.to_dict()
        opportunities.append(build_opportunity(cluster, items, assessment, article_lookup, validation))

    incoherent = sum(1 for v in validation_results.values() if v["verdict"] == "INCOHERENT")
    log.info(
        "[VALIDATION] %d cluster(s) coherent(s), %d ambigu(s), %d incoherent(s) rejete(s)",
        sum(1 for v in validation_results.values() if v["verdict"] == "COHERENT"),
        sum(1 for v in validation_results.values() if v["verdict"] == "AMBIGU"),
        incoherent,
    )

    relevant_total = sum(a["relevant_evidence_count"] for a in quality_results.values())
    independent_ok = sum(1 for a in quality_results.values() if a["independent_evidence_count"] >= 2)
    log.info("[QUALITY] %d preuve(s) pertinente(s) au total", relevant_total)
    log.info("[QUALITY] %d cluster(s) avec au moins 2 sources independantes", independent_ok)

    retained = [o for o in opportunities if is_retained(o)]
    log.info("[GATE] %d opportunite(s) retenue(s)", len(retained))

    # Business Analysis runs ONLY on what survived both gates: analysing an
    # incoherent pile would produce a plausible dossier about a problem that
    # does not exist.
    dossiers: dict[str, dict] = {}
    for opportunity in retained:
        cluster_id = opportunity["cluster"]["cluster_id"]
        dossier = analyse(
            opportunity["id"],
            validation_results[cluster_id],
            evidence_by_cluster[cluster_id],
            article_lookup,
        )
        dossiers[opportunity["id"]] = dossier.to_dict()
        opportunity["business_analysis"] = dossier.to_dict()
    log.info("[BUSINESS] %d dossier(s) business construit(s)", len(dossiers))

    # What still has to be checked before an experiment or a human decision.
    plans: dict[str, dict] = {}
    for opportunity in retained:
        cluster_id = opportunity["cluster"]["cluster_id"]
        investigation = build_investigation_plan(
            opportunity["business_analysis"], validation_results[cluster_id]
        )
        plans[opportunity["id"]] = investigation.to_dict()
        opportunity["investigation_plan"] = investigation.to_dict()
    open_high = sum(
        1 for p in plans.values() for q in p["questions"]
        if q["priority"] == "HIGH" and q["status"] == "UNVERIFIED"
    )
    log.info("[EXPERIMENT] %d plan(s) d'investigation, %d question(s) HIGH ouverte(s)",
             len(plans), open_high)

    # Consolidation is the ONLY place allowed to compute the aggregated
    # epistemic state: knowledge_state.json holds states per (opportunity,
    # question), and turning those into one state per opportunity involves
    # conservative conflict rules that live in _epistemic_state(). Running
    # it here makes that state available to whatever comes next, so no
    # later layer ever has to re-derive it and become a second knowledge
    # engine.
    #
    # No research is run: the Research Engine performs real network calls,
    # and the pipeline must stay deterministic and offline. With no
    # research, every claim is honestly reported as NO_RESEARCH_PERFORMED
    # -- which is NOT the same thing as "researched and still unknown",
    # and that distinction is preserved in the diagnostics below.
    # Runs on EVERY opportunity, not only the retained ones. The audit found
    # 9 of 10 opportunities with no epistemic field at all, while the API
    # lists them all -- a downstream consumer would hit undefined behaviour.
    # Consolidation handles a non-retained opportunity fine: with no
    # investigation plan it honestly reports "nothing to consolidate"
    # instead of leaving a hole.
    for opportunity in opportunities:
        consolidation = consolidate(opportunity, {})
        opportunity["epistemic"] = {
            "state": consolidation.epistemic_state,
            "knowledge_summary": consolidation.knowledge_summary,
            "diagnostics": consolidation.diagnostics,
            "operational_status": consolidation.operational_status,
            "consolidated_at": consolidation.consolidated_at,
            "source": "opportunity_consolidation",
        }
    log.info("[CONSOLIDATION] %d opportunite(s) avec etat epistemique agrege (%s)",
             len(opportunities),
             ", ".join(sorted({o["epistemic"]["state"] for o in opportunities})) or "aucune")

    # Business Qualification is deterministic and offline, so it belongs in
    # the pipeline: persisting its output means the future Ranking consumes
    # these values instead of recomputing them. Same pattern as the
    # epistemic axis above -- one producer, one source of truth.
    for opportunity in opportunities:
        qualification = qualify(opportunity, {"epistemic_state": opportunity["epistemic"]["state"]})
        opportunity["business"] = {
            "business_value": qualification.business_value,
            "business_dimensions": qualification.business_dimensions,
            "unknown_dimensions": qualification.unknown_dimensions,
            "qualification": qualification.qualification,
            "epistemic_confidence": qualification.epistemic_confidence,
            "qualified_at": qualification.qualified_at,
            "source": "business_qualification",
        }
    log.info("[BUSINESS QUALIFICATION] %d opportunite(s) qualifiee(s) (%s)",
             len(opportunities),
             ", ".join(sorted({o["business"]["qualification"] for o in opportunities})))

    # Ranking is now the official source of operational priority. It runs
    # last, on data every earlier engine has already enriched, and it
    # recomputes nothing. The legacy hybrid score stays in the data as a
    # historical/diagnostic field but no longer decides any order here.
    ranked = rank_opportunities(opportunities)
    ranking_by_id = {item.opportunity_id: item for item in ranked}
    for opportunity in opportunities:
        item = ranking_by_id[opportunity["id"]]
        opportunity["priority_band"] = item.priority_band
        opportunity["rank_within_band"] = item.rank_within_band
        opportunity["ranking_reasons"] = item.ranking_reasons

    ranking_order = {item.opportunity_id: position for position, item in enumerate(ranked)}
    opportunities.sort(key=lambda o: ranking_order[o["id"]])

    if opportunities:
        top = opportunities[0]
        log.info("[RANKING] %s | rang %s | %s",
                 top["priority_band"], top["rank_within_band"], top["id"])
        bands = Counter(o["priority_band"] for o in opportunities)
        log.info("[RANKING] bandes : %s",
                 ", ".join("{}={}".format(band, bands[band]) for band in BAND_ORDER if bands[band]))
    else:
        log.info("[RANKING] aucun candidat")

    MEMORY.mkdir(exist_ok=True)
    (MEMORY / "evidence.json").write_text(json.dumps(evidence_by_cluster, indent=2, ensure_ascii=False), encoding="utf-8")
    (MEMORY / "evidence_quality.json").write_text(json.dumps(quality_results, indent=2, ensure_ascii=False), encoding="utf-8")
    (MEMORY / "validation.json").write_text(json.dumps(validation_results, indent=2, ensure_ascii=False), encoding="utf-8")
    (MEMORY / "business_analysis.json").write_text(json.dumps(dossiers, indent=2, ensure_ascii=False), encoding="utf-8")
    (MEMORY / "investigation_plans.json").write_text(json.dumps(plans, indent=2, ensure_ascii=False), encoding="utf-8")
    (MEMORY / "opportunities.json").write_text(json.dumps(opportunities, indent=2, ensure_ascii=False), encoding="utf-8")

    return opportunities


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=None, help="articles JSON file (default: memory/articles.json)")
    args = parser.parse_args()

    all_opportunities = run(args.input)
    retained = [o for o in all_opportunities if is_retained(o)]

    print()
    if not retained:
        print("0 opportunite retenue sur ce lot d'articles. C'est un resultat valide : la qualite prime sur la quantite.")
    for opp in retained:
        print("=" * 60)
        print(explain(opp))
        if opp.get("business_analysis"):
            print()
            print(render_dossier(opp["business_analysis"]))
        if opp.get("investigation_plan"):
            print()
            print(render_plan(opp["investigation_plan"]))
