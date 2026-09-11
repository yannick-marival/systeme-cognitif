"""Evidence Quality Gate.

The Evidence Engine asks "what evidence can we find?".
The Quality Gate asks "is this evidence good enough to let the opportunity
through?". These are deliberately separate concerns (brief section 8).

Absolute rule (brief section 18): no evidence = no claim. When the data
does not support a conclusion, "PREUVES INSUFFISANTES" is a valid, final
answer -- not a temporary state to be scored around.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

MIN_RELEVANT_EVIDENCE = 3
MIN_INDEPENDENT_EVIDENCE = 2
MIN_PLATFORMS = 2
FRESHNESS_WINDOW_DAYS = 180
RELEVANCE_FLOOR = 0.12

STATUSES_INSUFFICIENT = {"BRUIT", "A_SURVEILLER", "REJETEE"}

# The gate judges evidence, so it tiers on evidence only.
EPISTEMIC_COMPONENTS = ("EVIDENCE", "INDEPENDENCE", "SOURCE_QUALITY", "FRESHNESS")

# Thresholds DERIVED on the epistemic-only scale, not transferred from the
# legacy hybrid score: 60/75 there meant something else entirely. Measured
# on real cases -- 3 sources (the bare minimum) scores ~76 here, 5 sources
# ~85, 8 sources ~94 -- so "strongly corroborated" has to sit near the top
# of the scale, otherwise the minimum would already qualify as strong.
EPISTEMIC_STRONG = 90.0
EPISTEMIC_CORROBORATED = 75.0


def _parse_date(value: str):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _freshness_score(evidence: list[dict], today: date) -> float:
    dates = [d for d in (_parse_date(e["date"]) for e in evidence) if d]
    if not dates:
        return 0.0
    age_days = max(0, (today - max(dates)).days)
    return round(max(0.0, 1 - age_days / FRESHNESS_WINDOW_DAYS) * 100, 1)


@dataclass
class QualityAssessment:
    candidate_article_id: str
    relevant_evidence_count: int
    independent_evidence_count: int
    platform_count: int
    commercial_signal_count: int
    pain_signal_present: bool
    need_signal_present: bool
    scores: dict
    status: str
    reasons: list[str]

    def to_dict(self) -> dict:
        return {
            "candidate_article_id": self.candidate_article_id,
            "relevant_evidence_count": self.relevant_evidence_count,
            "independent_evidence_count": self.independent_evidence_count,
            "platform_count": self.platform_count,
            "commercial_signal_count": self.commercial_signal_count,
            "pain_signal_present": self.pain_signal_present,
            "need_signal_present": self.need_signal_present,
            "scores": self.scores,
            "status": self.status,
            "reasons": self.reasons,
        }


def evaluate(candidate_article_id: str, evidence: list[dict], today: date | None = None) -> QualityAssessment:
    today = today or date.today()
    reasons: list[str] = []

    relevant = [e for e in evidence if e["source_type"] == "direct" or e["relevance_score"] >= RELEVANCE_FLOOR]

    independent_families = {e["family_id"] for e in relevant}
    independent_count = len(independent_families)

    platform_count = len({e["platform"] for e in relevant})

    commercial = [e for e in relevant if e["evidence_type"] == "COMMERCIALE"]
    pain_present = any(e["evidence_type"] == "DOULEUR" for e in relevant)
    need_present = any(e["evidence_type"] == "BESOIN" for e in relevant)

    avg_source_quality = (
        sum(e["source_quality"] for e in relevant) / len(relevant) if relevant else 0.0
    )

    scores = {
        "PAIN": 100.0 if pain_present else 0.0,
        "DEMAND": 100.0 if need_present else (50.0 if pain_present else 0.0),
        "COMMERCIAL": round(min(100.0, len(commercial) * 35.0), 1),
        "EVIDENCE": round(min(100.0, len(relevant) * 12.0), 1),
        "INDEPENDENCE": round(min(100.0, independent_count * 30.0), 1),
        "SOURCE_QUALITY": round(avg_source_quality * 100, 1),
        "FRESHNESS": _freshness_score(relevant, today),
    }
    weights = {
        "PAIN": 0.20, "DEMAND": 0.15, "COMMERCIAL": 0.15, "EVIDENCE": 0.15,
        "INDEPENDENCE": 0.20, "SOURCE_QUALITY": 0.10, "FRESHNESS": 0.05,
    }
    # Purely epistemic strength: how solid is the evidence, with no business
    # dimension mixed in. This is what the gate tiers on.
    scores["EPISTEMIC_STRENGTH"] = round(
        sum(scores[k] for k in EPISTEMIC_COMPONENTS) / len(EPISTEMIC_COMPONENTS), 1)

    # LEGACY -- kept only because the API, the pipeline and the dashboard
    # still read it. It mixes business (PAIN/DEMAND/COMMERCIAL) with
    # epistemic dimensions, which is exactly why the gate no longer uses it
    # and why Business Qualification refuses it as an input. Read-only,
    # never a basis for a new computation.
    scores["OPPORTUNITY"] = round(sum(scores[k] * w for k, w in weights.items()), 1)

    # --- Gate logic -----------------------------------------------------
    # Each rejection reason is explicit and traceable: the human must be
    # able to see exactly why an opportunity was or wasn't let through.
    if len(relevant) < MIN_RELEVANT_EVIDENCE:
        status = "A_SURVEILLER"
        reasons.append(f"Seulement {len(relevant)} preuve(s) pertinente(s) (minimum {MIN_RELEVANT_EVIDENCE}).")
    elif independent_count < MIN_INDEPENDENT_EVIDENCE:
        status = "A_SURVEILLER"
        reasons.append(
            f"Seulement {independent_count} source(s) indépendante(s) (minimum {MIN_INDEPENDENT_EVIDENCE}) "
            "-- les autres preuves appartiennent à la même famille (doublons / reprises)."
        )
    elif platform_count < MIN_PLATFORMS:
        status = "A_SURVEILLER"
        reasons.append(f"Une seule plateforme représentée (minimum {MIN_PLATFORMS}).")
    elif not pain_present and not need_present:
        status = "A_SURVEILLER"
        reasons.append("Aucune preuve directe de douleur ou de besoin concret.")
    elif scores["EPISTEMIC_STRENGTH"] >= EPISTEMIC_STRONG and commercial:
        status = "OPPORTUNITE_FORTE"
        reasons.append("Preuves corroborées, indépendantes, multi-plateformes, avec signal commercial.")
    elif scores["EPISTEMIC_STRENGTH"] >= EPISTEMIC_CORROBORATED:
        status = "CORROBOREE"
        reasons.append("Preuves suffisantes et indépendantes pour justifier une investigation.")
    else:
        status = "INTERESSANTE"
        reasons.append("Signal réel mais encore insuffisamment corroboré.")

    return QualityAssessment(
        candidate_article_id=candidate_article_id,
        relevant_evidence_count=len(relevant),
        independent_evidence_count=independent_count,
        platform_count=platform_count,
        commercial_signal_count=len(commercial),
        pain_signal_present=pain_present,
        need_signal_present=need_present,
        scores=scores,
        status=status,
        reasons=reasons,
    )
