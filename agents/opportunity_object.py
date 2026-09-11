"""Assembles the normalized Opportunity object (brief section 14) from a
candidate signal, its evidence, and its quality assessment -- and produces
the human-readable explanation every opportunity must be able to give
(brief section 17: "Pourquoi cette opportunite ?")."""
from __future__ import annotations

from datetime import datetime, timezone


def build_opportunity(cluster, evidence_items: list[dict], assessment, article_lookup: dict,
                       validation=None) -> dict:
    representative_article = article_lookup[cluster.representative_article_id]
    now = datetime.now(timezone.utc).isoformat()

    # The Validation Engine's extracted sentence states the problem far
    # better than one article's title -- but only when it actually judged
    # the cluster coherent enough to produce one.
    statement = representative_article.get("title") or "(non renseigne)"
    statement_source = cluster.representative_article_id
    if validation is not None and validation.problem_statement:
        statement = validation.problem_statement
        statement_source = validation.problem_statement_source_id

    sources = [
        {"platform": e["platform"], "title": e["title"], "url": e["url"], "date": e["date"]}
        for e in evidence_items
    ]

    return {
        "id": f"opp_{cluster.cluster_id}",
        "problem": {
            "statement": statement,
            "statement_source_article_id": statement_source,
            "category": "/".join(sorted(cluster.matched_categories.keys())),
            "severity": assessment.scores["PAIN"],
        },
        "market": {
            "audience": validation.audience_terms if validation else None,
            "audience_confidence": validation.audience_confidence if validation else None,
            "industry": None,
            "geography": None,
        },
        "validation": validation.to_dict() if validation else None,
        "cluster": {
            "cluster_id": cluster.cluster_id,
            "member_article_ids": cluster.member_article_ids,
            "size": len(cluster.member_article_ids),
        },
        "evidence": {
            "count": assessment.relevant_evidence_count,
            "independent_count": assessment.independent_evidence_count,
            "platform_count": assessment.platform_count,
            "commercial_count": assessment.commercial_signal_count,
        },
        "competition": {
            "existing_solutions": [],
            "saturation": None,
        },
        "scores": assessment.scores,
        "status": assessment.status,
        "reasons": assessment.reasons,
        "sources": sources,
        "created_at": now,
        "updated_at": now,
    }


def explain(opportunity: dict) -> str:
    s = opportunity["scores"]
    ev = opportunity["evidence"]
    platforms = sorted({src["platform"] for src in opportunity["sources"]})
    lines = [
        "PROBLEME",
        opportunity["problem"]["statement"],
        "",
        "CLUSTER",
        f"{opportunity['cluster']['size']} article(s) regroupe(s) sous le meme probleme.",
        "",
        *_validation_lines(opportunity),
        "PREUVES",
        f"{ev['count']} element(s) pertinent(s).",
        "",
        "INDEPENDANCE",
        f"{ev['independent_count']} source(s) reellement independante(s).",
        "",
        "SOURCES",
        ", ".join(platforms) if platforms else "(aucune)",
        "",
        "SIGNAL COMMERCIAL",
        f"{ev['commercial_count']} indice(s).",
        "",
        "SCORES",
        (
            f"PAIN {s['PAIN']} | DEMAND {s['DEMAND']} | COMMERCIAL {s['COMMERCIAL']} | "
            f"EVIDENCE {s['EVIDENCE']} | INDEPENDENCE {s['INDEPENDENCE']} | "
            f"SOURCE_QUALITY {s['SOURCE_QUALITY']} | FRESHNESS {s['FRESHNESS']}"
        ),
        f"OPPORTUNITY {s['OPPORTUNITY']}",
        "",
        f"STATUT: {opportunity['status']}",
        "",
        "CONCLUSION",
        _conclusion(opportunity["status"], opportunity["reasons"]),
    ]
    return "\n".join(lines)


def _validation_lines(opportunity: dict) -> list[str]:
    validation = opportunity.get("validation")
    if not validation:
        return []

    coherence = validation["coherence"]
    lines = [
        "COHERENCE",
        f"Verdict: {validation['verdict']} -- noyau commun: "
        f"{', '.join(coherence['core_terms']) or '(aucun)'}",
        f"Couverture moyenne {coherence['mean_coverage']:.0%}, densite des liens "
        f"{coherence['pair_density']:.0%}.",
    ]
    if coherence["outliers"]:
        lines.append(f"Elements hors sujet: {', '.join(coherence['outliers'])}.")
    lines.append("")

    if validation["unknowns"]:
        lines += [
            "CE QUE LE SYSTEME NE SAIT PAS",
            ", ".join(validation["unknowns"]) + ".",
            "",
        ]
    return lines


_INSUFFICIENT_STATUSES = {"A_SURVEILLER", "BRUIT", "REJETEE"}


def _conclusion(status: str, reasons: list[str]) -> str:
    reason_text = " ".join(reasons)
    if status in _INSUFFICIENT_STATUSES:
        return f"Preuves insuffisantes pour l'instant. {reason_text}"
    return f"Opportunite suffisamment corroboree pour investigation humaine. {reason_text}"
