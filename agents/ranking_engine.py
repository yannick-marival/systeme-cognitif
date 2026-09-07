"""Ranking Engine (Chapter 12) -- what deserves human attention, and why.

This layer answers a question none of the previous ones asked: among the
opportunities already detected, proven, consolidated and qualified, which
ones should a human look at first?

It CONSUMES what the earlier layers produced and recomputes nothing:

    epistemic_state, diagnostics   <- opportunity_consolidation
    business_value, confidence     <- business_qualification

NO priority_score, NO composite. A single number blending business value
with epistemic confidence is exactly the hybrid the project spent
chapters removing, and it would hide the decision instead of explaining
it. The output is a BAND plus causal reasons:

    gating -> epistemic state -> priority band -> order within band

WHY THE EPISTEMIC STATE PICKS THE BAND, NOT THE BUSINESS VALUE.
An earlier draft keyed the band on business value alone and labelled a
SUPPORTED opportunity with modest value "TROP_INCERTAIN" -- calling the
most certain item in the set "too uncertain". State decides the band;
value decides the rank inside it.

WHY CONFIDENCE DOES NOT MOVE THE BAND. `epistemic_confidence` is already
capped at 60 when the state is UNKNOWN (business_qualification). Letting
low confidence demote the band as well would count the same signal twice.
It orders within a band, nothing more.

NO NEW THRESHOLDS ARE INVENTED. "High business value" reuses the
qualification labels established in Chapter 11 (STRONG / EXCEPTIONAL),
so this module introduces no unjustified number of its own.

A REFUTED opportunity is set aside, never deleted: it stays in the data
with its reason, because knowing something was refuted is knowledge.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from agents.business_qualification import UNKNOWN as UNKNOWN_VALUE
from agents.evidence_update import REFUTED, SUPPORTED, UNKNOWN
from agents.opportunity_consolidation import NO_RESEARCH_PERFORMED

# --- Bands, in the order a human should read them ---------------------------

A_EXPLOITER = "A_EXPLOITER"
A_INVESTIGUER = "A_INVESTIGUER"
A_SURVEILLER = "A_SURVEILLER"
TROP_INCERTAIN = "TROP_INCERTAIN"
ECARTEE = "ECARTEE"

BAND_ORDER = (A_EXPLOITER, A_INVESTIGUER, A_SURVEILLER, TROP_INCERTAIN, ECARTEE)

# --- Reasons: causal and human-readable -------------------------------------

REASON_REFUTED = "etat_epistemique_refute"
REASON_SUPPORTED_STRONG = "opportunite_etayee_et_business_fort"
REASON_UNKNOWN_STRONG = "business_fort_mais_connaissance_incomplete"
REASON_SUPPORTED_WEAK = "preuve_suffisante_mais_valeur_business_limitee"
REASON_NEVER_RESEARCHED = "jamais_recherche"
REASON_RESEARCH_INCONCLUSIVE = "recherche_menee_sans_preuve_concluante"
REASON_NO_INVESTIGATION_PLAN = "aucune_question_de_validation_ouverte"
REASON_LOW_VALUE_AND_UNKNOWN = "valeur_business_faible_et_connaissance_absente"
REASON_VALUE_NOT_MEASURABLE = "valeur_business_non_mesurable"

# "High business value" = the qualification labels from Chapter 11. Reusing
# them means this module invents no threshold of its own.
STRONG_QUALIFICATIONS = ("STRONG", "EXCEPTIONAL")
MODERATE_QUALIFICATIONS = ("INTERESTING",)


@dataclass
class RankedOpportunity:
    opportunity_id: str
    priority_band: str
    ranking_reasons: List[str]
    rank_within_band: Optional[int] = None
    epistemic_state: str = UNKNOWN
    business_value: object = UNKNOWN_VALUE
    epistemic_confidence: object = UNKNOWN_VALUE
    qualification: Optional[str] = None
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "opportunity_id": self.opportunity_id,
            "priority_band": self.priority_band,
            "rank_within_band": self.rank_within_band,
            "ranking_reasons": self.ranking_reasons,
            "epistemic_state": self.epistemic_state,
            "business_value": self.business_value,
            "epistemic_confidence": self.epistemic_confidence,
            "qualification": self.qualification,
            "notes": self.notes,
        }


def _epistemic(opportunity: dict) -> dict:
    return opportunity.get("epistemic") or {}


def _business(opportunity: dict) -> dict:
    return opportunity.get("business") or {}


def _research_reason(epistemic: dict) -> str:
    """Distinguishes three genuinely different situations that all read
    UNKNOWN, and must not be collapsed into one."""
    diagnostics = epistemic.get("diagnostics") or []
    if NO_RESEARCH_PERFORMED in diagnostics:
        return REASON_NEVER_RESEARCHED
    if not diagnostics:
        # no validation question was ever opened: there was nothing to research
        return REASON_NO_INVESTIGATION_PLAN
    return REASON_RESEARCH_INCONCLUSIVE


def rank_opportunity(opportunity: dict) -> RankedOpportunity:
    """Assign one opportunity to a band, with the reasons that put it there.

    `rank_within_band` is left unset: a rank only means something relative
    to the other opportunities, so it is assigned by rank_opportunities().
    """
    epistemic = _epistemic(opportunity)
    business = _business(opportunity)

    state = epistemic.get("state", UNKNOWN)
    value = business.get("business_value", UNKNOWN_VALUE)
    qualification = business.get("qualification")
    confidence = business.get("epistemic_confidence", UNKNOWN_VALUE)

    reasons: List[str] = []
    notes: List[str] = []

    if state == REFUTED:
        # Set aside, never removed: a refutation is knowledge worth keeping.
        band = ECARTEE
        reasons.append(REASON_REFUTED)
    elif value == UNKNOWN_VALUE:
        # Gating: too few business dimensions were measurable to place this
        # in a value-based band. That is an absence of measurement, NOT a
        # low value -- so it is watched, not discarded.
        band = A_SURVEILLER
        reasons.append(REASON_VALUE_NOT_MEASURABLE)
        notes.append("Valeur business non mesurable : absence de mesure, pas valeur faible.")
    elif state == SUPPORTED:
        if qualification in STRONG_QUALIFICATIONS:
            band = A_EXPLOITER
            reasons.append(REASON_SUPPORTED_STRONG)
        else:
            # An established opportunity is never "too uncertain", whatever
            # its business value: it is simply not attractive enough yet.
            band = A_SURVEILLER
            reasons.append(REASON_SUPPORTED_WEAK)
    else:  # UNKNOWN
        research_reason = _research_reason(epistemic)
        if qualification in STRONG_QUALIFICATIONS:
            band = A_INVESTIGUER
            reasons.append(REASON_UNKNOWN_STRONG)
            reasons.append(research_reason)
        elif qualification in MODERATE_QUALIFICATIONS:
            band = A_SURVEILLER
            reasons.append(research_reason)
        else:
            band = TROP_INCERTAIN
            reasons.append(REASON_LOW_VALUE_AND_UNKNOWN)
            reasons.append(research_reason)

    return RankedOpportunity(
        opportunity_id=opportunity.get("id", "unknown"),
        priority_band=band, ranking_reasons=reasons,
        epistemic_state=state, business_value=value,
        epistemic_confidence=confidence, qualification=qualification,
        notes=notes,
    )


def _ordering_key(ranked: RankedOpportunity):
    """Lexicographic and total: business value, then confidence, then id.

    The id is the tie-breaker so the result cannot depend on the order of
    the input list. Numbers here ORDER, they never score -- an unmeasurable
    value sorts last without being treated as zero.
    """
    value = ranked.business_value if isinstance(ranked.business_value, (int, float)) else -1.0
    confidence = ranked.epistemic_confidence if isinstance(ranked.epistemic_confidence, (int, float)) else -1.0
    return (-value, -confidence, ranked.opportunity_id)


def rank_opportunities(opportunities) -> List[RankedOpportunity]:
    """Rank a set of opportunities: bands first, then order inside each band.

    Deterministic and independent of the input ordering.
    """
    ranked = [rank_opportunity(opportunity) for opportunity in opportunities]

    for band in BAND_ORDER:
        in_band = sorted((r for r in ranked if r.priority_band == band), key=_ordering_key)
        for position, item in enumerate(in_band, start=1):
            item.rank_within_band = position

    return sorted(ranked, key=lambda r: (BAND_ORDER.index(r.priority_band), r.rank_within_band))


def render(ranked_list) -> str:
    rows = [r.to_dict() if isinstance(r, RankedOpportunity) else r for r in ranked_list]
    out = ["=" * 78, " RANKING", "=" * 78, "",
           "{:<18} {:<15} {:>4} {:<10} {:>8} {:>6}".format(
               "id", "band", "rk", "etat", "business", "conf"), "-" * 78]
    for row in rows:
        out.append("{:<18} {:<15} {:>4} {:<10} {:>8} {:>6}".format(
            row["opportunity_id"][:18], row["priority_band"], row["rank_within_band"] or "-",
            row["epistemic_state"], str(row["business_value"]), str(row["epistemic_confidence"])))
        out.append("     raisons: {}".format(", ".join(row["ranking_reasons"])))
    out += ["", "Aucun score de priorite unique n'est produit : la bande vient de",
            "l'etat epistemique, l'ordre interne de la valeur business."]
    return "\n".join(out)
