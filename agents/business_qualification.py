"""Business Qualification (Chapter 11) -- two independent axes.

The 10.5 audit measured the problem: the legacy `OPPORTUNITY` score is
50% epistemic by weight, so going from 3 to 8 independent sources raised
it from 64.1 to 75.1 with PAIN/DEMAND/COMMERCIAL unchanged -- crossing the
OPPORTUNITE_FORTE threshold on evidence alone. Confidence was silently
converting into apparent business value.

This module replaces that single number with two that never mix:

    BUSINESS VALUE       -- "if the problem is real, is this worth money?"
    EPISTEMIC CONFIDENCE -- "how sure are we the problem is real?"

They answer different questions and are never averaged or multiplied
here. A 90/35 opportunity (promising, unproven) and a 45/90 one (well
established, unattractive) are radically different situations, and both
stay representable.

WHAT BUSINESS VALUE MAY READ: PAIN, DEMAND, COMMERCIAL, and the
business_analysis block (audience, monetisation).
WHAT IT MUST NEVER READ: EVIDENCE, INDEPENDENCE, SOURCE_QUALITY,
FRESHNESS. Those are the epistemic axis; using them here would rebuild
the exact contamination this chapter exists to remove. `FORBIDDEN_INPUTS`
names them and a test enforces it.

UNKNOWN IS NOT ZERO. A dimension nobody has researched yet is UNKNOWN,
never 0: scoring an unresearched opportunity as "worthless" would punish
it for the system's own ignorance. Unknown dimensions are excluded from
the weighted sum, the remaining weights are renormalised, and the missing
ones are reported.

The legacy `OPPORTUNITY` score is left untouched (it is still read by the
API, the pipeline and the dashboard) but is never an input here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

UNKNOWN = "UNKNOWN"

# Epistemic dimensions. Listed to be excluded, not to be used.
FORBIDDEN_INPUTS = ("EVIDENCE", "INDEPENDENCE", "SOURCE_QUALITY", "FRESHNESS", "OPPORTUNITY")

# Business dimensions actually feedable from data the repository really
# produces -- checked against memory/business_analysis.json, not imagined.
# Weights are explicit, documented and easy to change.
DIMENSION_WEIGHTS = {
    "PAIN": 0.30,                  # a felt problem is the foundation
    "DEMAND": 0.25,                # people actively looking for a way out
    "COMMERCIAL": 0.25,            # observed economic activity around it
    "AUDIENCE_CLARITY": 0.10,      # can we name who suffers?
    "MONETIZATION_CLARITY": 0.10,  # is a plausible model even visible?
}

# COMPETITION is deliberately OUT of the weighted sum. Its direction is
# genuinely ambiguous -- rivals prove a market exists AND reduce the room
# in it -- and encoding a business judgement we cannot justify would be
# exactly the kind of invented certainty this project refuses. It is
# reported as context alongside the score instead.
CONTEXT_DIMENSIONS = ("COMPETITION",)

# At least this share of the weight must be known, otherwise the value is
# UNKNOWN rather than a number computed from almost nothing.
MIN_KNOWN_WEIGHT = 0.5

# Thresholds for the business axis only. Deliberately NOT the legacy
# gate's 60/75: those came from a contaminated score and carry no meaning
# on a business-only scale. Evenly spaced bands over a renormalised
# 0-100 range, so a level is readable without knowing the formula.
QUALIFICATION_BANDS = (
    (85, "EXCEPTIONAL"),
    (70, "STRONG"),
    (50, "INTERESTING"),
    (30, "WEAK"),
    (0, "LOW"),
)


@dataclass
class BusinessQualification:
    opportunity_id: str
    business_value: object            # float, or UNKNOWN
    business_dimensions: Dict[str, object]
    unknown_dimensions: List[str]
    context_dimensions: Dict[str, object]
    qualification: str
    epistemic_confidence: object      # float, or UNKNOWN
    knowledge_state: Optional[str]
    weights_used: Dict[str, float]
    explanation: List[str]
    qualified_at: str
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "opportunity_id": self.opportunity_id,
            "business_value": self.business_value,
            "business_dimensions": self.business_dimensions,
            "unknown_dimensions": self.unknown_dimensions,
            "context_dimensions": self.context_dimensions,
            "qualification": self.qualification,
            "epistemic_confidence": self.epistemic_confidence,
            "knowledge_state": self.knowledge_state,
            "weights_used": self.weights_used,
            "explanation": self.explanation,
            "qualified_at": self.qualified_at,
            "notes": self.notes,
        }


def _audience_clarity(business_analysis: dict):
    """How clearly is the sufferer identified? Never invented: no audience
    block at all means UNKNOWN, not zero."""
    audience = (business_analysis or {}).get("audience")
    if not audience:
        return UNKNOWN
    identified = audience.get("identified") or []
    if not identified:
        return UNKNOWN
    confidence = audience.get("confidence")
    if confidence == "medium":
        return 75.0
    if confidence == "low":
        return 45.0
    return UNKNOWN


def _monetization_clarity(business_analysis: dict):
    """Is a plausible business model even visible in the evidence?"""
    monetization = (business_analysis or {}).get("monetization")
    if not monetization:
        return UNKNOWN
    hypotheses = monetization.get("hypotheses") or []
    if not hypotheses:
        return UNKNOWN          # nothing observed -- not "no model exists"
    return min(100.0, 40.0 + 20.0 * len(hypotheses))


def _competition_context(business_analysis: dict) -> Dict[str, object]:
    solutions = (business_analysis or {}).get("existing_solutions")
    if solutions is None:
        return {"COMPETITION": UNKNOWN}
    confirmed = [s for s in solutions if s.get("type") == "FACT"]
    return {
        "COMPETITION": {
            "existing_solutions": len(confirmed),
            "reading": "un marche servi (validation) autant qu'occupe (saturation) "
                       "-- direction volontairement non tranchee",
        }
    }


def _business_dimensions(opportunity: dict) -> Dict[str, object]:
    scores = opportunity.get("scores") or {}
    business_analysis = opportunity.get("business_analysis") or {}

    dimensions: Dict[str, object] = {}
    for name in ("PAIN", "DEMAND", "COMMERCIAL"):
        value = scores.get(name)
        dimensions[name] = float(value) if isinstance(value, (int, float)) else UNKNOWN
    dimensions["AUDIENCE_CLARITY"] = _audience_clarity(business_analysis)
    dimensions["MONETIZATION_CLARITY"] = _monetization_clarity(business_analysis)
    return dimensions


def _epistemic_confidence(opportunity: dict, consolidated: Optional[dict]):
    """ADAPTER, not a recomputation.

    Reads the confidence the earlier chapters already produced and exposes
    it on its own axis. This is the epistemic half of the legacy score,
    finally isolated instead of blended into a business number.
    """
    scores = opportunity.get("scores") or {}
    parts = [scores[name] for name in ("EVIDENCE", "INDEPENDENCE", "SOURCE_QUALITY", "FRESHNESS")
             if isinstance(scores.get(name), (int, float))]
    if not parts:
        return UNKNOWN
    confidence = sum(parts) / len(parts)

    # A consolidated opportunity whose knowledge is still UNKNOWN cannot
    # claim high confidence, however good its source metrics look.
    if consolidated and consolidated.get("epistemic_state") == "UNKNOWN":
        confidence = min(confidence, 60.0)
    return round(confidence, 1)


def _qualification(business_value) -> str:
    if business_value == UNKNOWN:
        return UNKNOWN
    for threshold, label in QUALIFICATION_BANDS:
        if business_value >= threshold:
            return label
    return "LOW"


def qualify(opportunity: dict, consolidated=None) -> BusinessQualification:
    """Produce the two axes for one opportunity. Never ranks, never merges."""
    consolidated_dict = consolidated.to_dict() if hasattr(consolidated, "to_dict") else consolidated

    dimensions = _business_dimensions(opportunity)
    known = {k: v for k, v in dimensions.items() if v != UNKNOWN}
    unknown = sorted(k for k, v in dimensions.items() if v == UNKNOWN)

    known_weight = sum(DIMENSION_WEIGHTS[k] for k in known)
    explanation: List[str] = []
    notes: List[str] = []

    if known_weight < MIN_KNOWN_WEIGHT:
        business_value = UNKNOWN
        weights_used: Dict[str, float] = {}
        notes.append(
            "Trop peu de dimensions business connues ({:.0%} du poids) : la valeur "
            "reste UNKNOWN. Un score calcule sur presque rien serait une fausse "
            "precision, et UNKNOWN n'est pas zero.".format(known_weight)
        )
    else:
        # Renormalise over what is known: an unresearched dimension must not
        # drag the score down as if it had been measured and found empty.
        weights_used = {k: round(DIMENSION_WEIGHTS[k] / known_weight, 4) for k in known}
        business_value = round(sum(known[k] * weights_used[k] for k in known), 1)
        for name in sorted(known, key=lambda n: -weights_used[n]):
            explanation.append("{} = {} (poids {:.0%})".format(name, known[name], weights_used[name]))
        if unknown:
            notes.append(
                "Dimensions inconnues exclues du calcul (jamais ramenees a 0) : {}.".format(
                    ", ".join(unknown))
            )

    return BusinessQualification(
        opportunity_id=opportunity.get("id", "unknown"),
        business_value=business_value,
        business_dimensions=dimensions,
        unknown_dimensions=unknown,
        context_dimensions=_competition_context(opportunity.get("business_analysis") or {}),
        qualification=_qualification(business_value),
        epistemic_confidence=_epistemic_confidence(opportunity, consolidated_dict),
        knowledge_state=(consolidated_dict or {}).get("epistemic_state"),
        weights_used=weights_used,
        explanation=explanation,
        qualified_at=datetime.now(timezone.utc).isoformat(),
        notes=notes,
    )


def render(qualification) -> str:
    q = qualification.to_dict() if isinstance(qualification, BusinessQualification) else qualification
    out = ["=" * 60, " BUSINESS QUALIFICATION", "=" * 60, "",
           "OPPORTUNITY", q["opportunity_id"], "",
           "BUSINESS VALUE       : {} / 100   [{}]".format(q["business_value"], q["qualification"]),
           "EPISTEMIC CONFIDENCE : {} / 100".format(q["epistemic_confidence"]),
           "KNOWLEDGE STATE      : {}".format(q["knowledge_state"] or UNKNOWN),
           "",
           "  (les deux axes sont independants : une piste peut etre attractive",
           "   et mal prouvee, ou bien prouvee et peu attractive)", "",
           "DIMENSIONS BUSINESS", "-" * 40]
    for name, value in q["business_dimensions"].items():
        out.append("  {:<22}: {}".format(name, value))
    if q["explanation"]:
        out += ["", "CALCUL", "-" * 40] + ["  " + line for line in q["explanation"]]
    if q["unknown_dimensions"]:
        out += ["", "NON MESURE (≠ zero)", "-" * 40,
                "  " + ", ".join(q["unknown_dimensions"])]
    context = q["context_dimensions"].get("COMPETITION")
    out += ["", "CONTEXTE", "-" * 40, "  COMPETITION : {}".format(context)]
    if q["notes"]:
        out += ["", "NOTES", "-" * 40] + ["  " + n for n in q["notes"]]
    return "\n".join(out)
