"""Experiment / Market Validation Engine (V1, deterministic).

Business Analysis answers "what does the evidence support?".
This module answers a different question:

    "What still has to be checked before this deserves an experiment
     or a human decision?"

It never decides that an opportunity is good or bad. It produces a
traceable investigation plan: critical unknowns, validation questions,
the kind of evidence that would answer each one, and a priority.

EPISTEMIC RULE, enforced throughout:

    FACT != HYPOTHESIS != UNKNOWN
    UNKNOWN != FALSE
    UNKNOWN != TRUE
    UNKNOWN == not established by the available evidence

Nothing is invented to fill a gap. A question is always attached to the
unknown or hypothesis it came from, so no question ever appears
"magically".

DESIGN NOTE -- why a fixed decision checklist.
The module does not only recycle the unknowns the dossier happened to
name. It audits the dossier against DECISION_CRITERIA: what a go/no-go
decision structurally requires. Saying "this dossier establishes nothing
about how frequent the problem is" is a statement about OUR KNOWLEDGE,
not about the world -- so it invents nothing, and it catches gaps the
previous layer never thought to declare.

Coverage is deliberately capped at PARTIAL for everything: a handful of
web anecdotes never ESTABLISHES market size, frequency or willingness to
pay. Three people complaining is not a frequency measurement.

NO LLM HERE, by design. A later LLM layer may rephrase questions or
suggest research angles on top of this output, but the chain must stay:
    DETERMINISTIC CORE -> LLM INTERPRETATION -> EVIDENCE CHECK
and never:
    LLM -> FACT
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

# --- Vocabulary --------------------------------------------------------------

UNVERIFIED = "UNVERIFIED"
VERIFIED = "VERIFIED"
REFUTED = "REFUTED"
INCONCLUSIVE = "INCONCLUSIVE"

HIGH = "HIGH"
MEDIUM = "MEDIUM"
LOW = "LOW"

NOT_ESTABLISHED = "NOT_ESTABLISHED"
PARTIAL = "PARTIAL"

# Investigation statuses. Note what is absent: no GOOD_IDEA, no PROFITABLE,
# no BUILD_IT. This module reports epistemic state, never a verdict.
BLOCKED = "BLOCKED"
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
MORE_EVIDENCE_REQUIRED = "MORE_EVIDENCE_REQUIRED"
READY_FOR_EXPERIMENT = "READY_FOR_EXPERIMENT"

NO_CRITICAL_UNKNOWNS = "NO_CRITICAL_UNKNOWNS_IDENTIFIED"

EVIDENCE_TYPES = (
    "MARKET_DATA", "COMPETITOR", "PRICING", "USER_BEHAVIOR", "CUSTOMER_SIGNAL",
    "TECHNICAL", "REGULATORY", "JOB_POSTING", "COMMUNITY", "SURVEY",
    "PUBLIC_DATA", "OTHER",
)

SOURCE_UNKNOWN = "BUSINESS_ANALYSIS_UNKNOWN"
SOURCE_HYPOTHESIS = "BUSINESS_ANALYSIS_HYPOTHESIS"
SOURCE_CRITERION = "DECISION_CRITERION"


# --- Coverage probes ---------------------------------------------------------
# Each probe reads ONLY the dossier's own structures and reports how far the
# evidence goes. None of them can return "ESTABLISHED": web evidence does not
# establish these things, and pretending otherwise is the failure mode this
# whole system exists to avoid.

def _has_commercial(dossier: dict, *needles: str) -> Optional[dict]:
    for signal in dossier.get("commercial_signals") or []:
        if any(n in signal["signal"].lower() for n in needles):
            return signal
    return None


# Each probe returns (coverage, pointer, strength). `strength` is the number
# of distinct source articles behind the partial evidence -- it decides
# whether the partial coverage is strong enough to lower a question's
# priority. Two anecdotes must never defuse a decision-critical question.
NOTHING = (NOT_ESTABLISHED, None, 0)


def _cover_market_size(dossier: dict):
    return NOTHING


def _cover_frequency(dossier: dict):
    sources = dossier.get("sources") or []
    if len(sources) >= 3:
        # several independent testimonies show the problem recurs -- that is
        # NOT a frequency measurement, hence PARTIAL and never more
        return (PARTIAL,
                "{} temoignages independants decrivent le probleme".format(len(sources)),
                len(sources))
    return NOTHING


def _cover_willingness_to_pay(dossier: dict):
    signal = _has_commercial(dossier, "depense", "abonnement", "prix")
    if signal:
        return (PARTIAL,
                "signal commercial observe : {} (sources {})".format(
                    signal["signal"], ", ".join(signal["sources"])),
                len(signal["sources"]))
    return NOTHING


def _cover_competition(dossier: dict):
    facts = [s for s in (dossier.get("existing_solutions") or []) if s.get("type") == "FACT"]
    if facts:
        sources = {src for s in facts for src in s.get("sources", [])}
        return (PARTIAL, "{} solution(s) existante(s) constatee(s)".format(len(facts)), len(sources))
    return NOTHING


def _cover_audience_access(dossier: dict):
    audience = (dossier.get("audience") or {}).get("identified") or []
    if audience:
        sources = {src for a in audience for src in a.get("sources", [])}
        return (PARTIAL,
                "audience identifiee : {}".format(", ".join(a["audience"] for a in audience)),
                len(sources))
    return NOTHING


def _cover_cost_to_solve(dossier: dict):
    return NOTHING


def _cover_technical(dossier: dict):
    built = [s for s in (dossier.get("existing_solutions") or []) if s.get("type") == "FACT"]
    if built:
        sources = {src for s in built for src in s.get("sources", [])}
        return (PARTIAL,
                "une solution comparable existe deja ({})".format(built[0]["solution"]),
                len(sources))
    return NOTHING


@dataclass(frozen=True)
class Criterion:
    id: str
    label: str
    critical: bool
    question: str
    evidence_required: Tuple[str, ...]
    why: str
    coverage: Callable[[dict], Tuple[str, Optional[str]]]


# What a go/no-go decision structurally requires. The `critical` flag marks
# the ones that can flip a decision on their own.
DECISION_CRITERIA = (
    Criterion(
        id="WILLINGNESS_TO_PAY", label="disposition a payer", critical=True,
        question="Existe-t-il des entreprises qui paient actuellement pour resoudre ce probleme, et combien ?",
        evidence_required=("PRICING", "CUSTOMER_SIGNAL", "COMPETITOR"),
        why="Une solution techniquement faisable mais sans disposition a payer ne constitue pas une opportunite commerciale.",
        coverage=_cover_willingness_to_pay,
    ),
    Criterion(
        id="MARKET_SIZE", label="taille du marche", critical=True,
        question="Existe-t-il des donnees publiques permettant d'estimer le nombre d'entreprises concernees ?",
        evidence_required=("MARKET_DATA", "PUBLIC_DATA"),
        why="Sans ordre de grandeur, l'ampleur de l'opportunite ne peut pas etre situee.",
        coverage=_cover_market_size,
    ),
    Criterion(
        id="PROBLEM_FREQUENCY", label="frequence reelle du probleme", critical=True,
        question="Existe-t-il des enquetes, sondages ou volumes de discussions montrant a quelle frequence ce probleme survient ?",
        evidence_required=("SURVEY", "COMMUNITY", "PUBLIC_DATA"),
        why="Quelques temoignages ne mesurent pas une frequence : un probleme rare peut etre tres visible.",
        coverage=_cover_frequency,
    ),
    Criterion(
        id="COMPETITION", label="niveau de concurrence", critical=True,
        question="Combien de solutions concurrentes existent deja, et sur quels segments sont-elles positionnees ?",
        evidence_required=("COMPETITOR", "PRICING"),
        why="Un probleme reel deja bien servi par des acteurs etablis n'est pas necessairement exploitable.",
        coverage=_cover_competition,
    ),
    Criterion(
        id="AUDIENCE_ACCESS", label="acces a la cible", critical=True,
        question="Par quels canaux cette audience peut-elle etre atteinte, et a quel cout ?",
        evidence_required=("USER_BEHAVIOR", "COMMUNITY", "MARKET_DATA"),
        why="Une cible identifiee mais inatteignable rend l'opportunite inexploitable en pratique.",
        coverage=_cover_audience_access,
    ),
    Criterion(
        id="COST_TO_SOLVE", label="cout de resolution", critical=False,
        question="Quel effort de developpement et de maintenance une solution comparable demande-t-elle ?",
        evidence_required=("TECHNICAL", "COMPETITOR"),
        why="Le cout de resolution conditionne la viabilite mais se precise surtout apres experimentation.",
        coverage=_cover_cost_to_solve,
    ),
    Criterion(
        id="TECHNICAL_FEASIBILITY", label="faisabilite technique", critical=False,
        question="Quelles contraintes techniques ou d'integration les solutions existantes rencontrent-elles ?",
        evidence_required=("TECHNICAL",),
        why="Apporte du contexte d'execution, rarement determinant a ce stade.",
        coverage=_cover_technical,
    ),
)

# Hypothesis families -> the question that would test them.
HYPOTHESIS_RULES = (
    (("abonnement", "saas"),
     "Existe-t-il des solutions comparables vendues par abonnement, et a quels prix ?",
     ("COMPETITOR", "PRICING"), MEDIUM),
    (("prestation", "service", "consulting"),
     "Existe-t-il des prestataires factures pour ce probleme, et a quel tarif ?",
     ("PRICING", "COMPETITOR"), MEDIUM),
    (("marketplace", "commission"),
     "Existe-t-il des places de marche prelevant une commission sur ce type de service ?",
     ("COMPETITOR", "PRICING"), MEDIUM),
    (("gain de temps", "temps"),
     "Existe-t-il des mesures ou temoignages quantifiant le temps consacre a cette tache ?",
     ("USER_BEHAVIOR", "SURVEY"), MEDIUM),
    (("erreur",),
     "Existe-t-il des donnees sur le cout ou la frequence des erreurs liees a cette tache ?",
     ("USER_BEHAVIOR", "PUBLIC_DATA"), LOW),
    (("cout", "couts"),
     "Existe-t-il des elements chiffrant le cout actuel de ce probleme pour les entreprises ?",
     ("MARKET_DATA", "PRICING"), MEDIUM),
    (("automatisation", "manuel"),
     "Existe-t-il des retours d'entreprises ayant automatise cette tache, et avec quel resultat ?",
     ("USER_BEHAVIOR", "COMMUNITY"), MEDIUM),
)


@dataclass
class ValidationQuestion:
    id: str
    question: str
    source_type: str
    related_unknown: Optional[str]
    related_hypothesis: Optional[str]
    priority: str
    evidence_required: List[str]
    reason: str
    status: str = UNVERIFIED
    source_articles: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "question": self.question,
            "source_type": self.source_type,
            "related_unknown": self.related_unknown,
            "related_hypothesis": self.related_hypothesis,
            "priority": self.priority,
            "evidence_required": self.evidence_required,
            "reason": self.reason,
            "status": self.status,
            "source_articles": self.source_articles,
        }


@dataclass
class CriticalUnknown:
    id: str
    label: str
    criterion_id: str
    coverage: str
    priority: str
    why: str
    partial_evidence: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "criterion_id": self.criterion_id,
            "coverage": self.coverage,
            "priority": self.priority,
            "why": self.why,
            "partial_evidence": self.partial_evidence,
        }


@dataclass
class InvestigationPlan:
    opportunity_id: str
    status: str
    problem_statement: Optional[str]
    critical_unknowns: List[CriticalUnknown]
    questions: List[ValidationQuestion]
    what_we_know: List[dict]
    what_we_assume: List[dict]
    what_we_dont_know: List[str]
    notes: List[str] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "opportunity_id": self.opportunity_id,
            "status": self.status,
            "problem_statement": self.problem_statement,
            "critical_unknowns": [u.to_dict() for u in self.critical_unknowns],
            "questions": [q.to_dict() for q in self.questions],
            "what_we_know": self.what_we_know,
            "what_we_assume": self.what_we_assume,
            "what_we_dont_know": self.what_we_dont_know,
            "notes": self.notes,
            "reasons": self.reasons,
        }

    def investigation_steps(self) -> List[ValidationQuestion]:
        """Questions ordered by priority then id -- the plan to work through."""
        rank = {HIGH: 0, MEDIUM: 1, LOW: 2}
        return sorted(self.questions, key=lambda q: (rank[q.priority], q.id))


# Below this many distinct sources, partial evidence is anecdotal and does
# not lower a question's priority. Observed defect: two testimonies of
# someone paying were downgrading "willingness to pay" -- the single most
# decision-critical question -- while the dossier itself flagged its own
# unknown as "au-dela des cas anecdotiques".
CORROBORATION_THRESHOLD = 3


def _priority(critical: bool, coverage: str, strength: int = 0) -> str:
    """Importance x uncertainty, deterministic.

    A decision-flipping criterion with nothing behind it is HIGH. It only
    drops to MEDIUM when the partial evidence is corroborated by enough
    distinct sources to be more than anecdote.
    """
    corroborated = coverage == PARTIAL and strength >= CORROBORATION_THRESHOLD
    if critical:
        return MEDIUM if corroborated else HIGH
    return LOW if corroborated else MEDIUM


def _blocked(opportunity_id: str, reason: str) -> InvestigationPlan:
    return InvestigationPlan(
        opportunity_id=opportunity_id, status=BLOCKED, problem_statement=None,
        critical_unknowns=[], questions=[], what_we_know=[], what_we_assume=[],
        what_we_dont_know=[], reasons=[reason],
    )


def _what_we_know(dossier: dict) -> List[dict]:
    """Established observations, phrased as statements about the world.

    The dossier's `facts` list only holds pain-marker claims ("the evidence
    describes this kind of burden"), which is a statement ABOUT the evidence
    and reads as useless in a plan. The genuinely established observations
    live in the dossier's structured sections -- workarounds actually in
    use, solutions actually found, audience actually named, commercial
    activity actually observed -- so they are surfaced here, each with its
    sources. Nothing is added: every line restates a dossier section.
    """
    known: List[dict] = []

    for workaround in dossier.get("current_workarounds") or []:
        known.append({
            "claim": "Le probleme est actuellement traite avec : {}".format(workaround["workaround"]),
            "type": "FACT", "source": ", ".join(workaround["sources"]),
            "evidence": workaround.get("evidence", ""),
        })

    for solution in dossier.get("existing_solutions") or []:
        if solution.get("type") != "FACT":
            continue
        known.append({
            "claim": "Une solution existante a ete constatee : {}".format(solution["solution"]),
            "type": "FACT", "source": ", ".join(solution["sources"]),
            "evidence": solution.get("evidence", ""),
        })

    for audience in (dossier.get("audience") or {}).get("identified") or []:
        known.append({
            "claim": "Audience confrontee au probleme : {}".format(audience["audience"]),
            "type": "FACT", "source": ", ".join(audience["sources"]),
            "evidence": audience.get("evidence", ""),
        })

    for signal in dossier.get("commercial_signals") or []:
        known.append({
            "claim": "Activite economique observee autour du probleme : {}".format(signal["signal"]),
            "type": "FACT", "source": ", ".join(signal["sources"]),
            "evidence": signal.get("evidence", ""),
        })

    known.extend(dossier.get("facts") or [])
    return known


def _hypothesis_question(text: str) -> Optional[Tuple[str, Tuple[str, ...], str]]:
    lowered = text.lower()
    for needles, question, evidence, priority in HYPOTHESIS_RULES:
        if any(n in lowered for n in needles):
            return question, evidence, priority
    return None


def plan(dossier, validation=None) -> InvestigationPlan:
    """Turn a business dossier into an investigation plan.

    `validation` is optional: when given, an incoherent opportunity is
    blocked before anything else is computed.
    """
    d = dossier.to_dict() if hasattr(dossier, "to_dict") else dossier
    opportunity_id = d.get("opportunity_id", "unknown")

    if validation is not None:
        verdict = validation["verdict"] if isinstance(validation, dict) else validation.verdict
        if verdict in ("INCOHERENT", "INDETERMINABLE"):
            return _blocked(
                opportunity_id,
                "Opportunity is not coherent (verdict {}). Business validation cannot proceed.".format(verdict),
            )

    if d.get("status") != "ANALYSABLE":
        return _blocked(
            opportunity_id,
            "Business analysis status is {} : no validation plan is produced.".format(d.get("status")),
        )

    facts = d.get("facts") or []
    monetization_hypotheses = (d.get("monetization") or {}).get("hypotheses") or []
    value_hypotheses = (d.get("value") or {}).get("hypotheses") or []

    if not facts:
        return InvestigationPlan(
            opportunity_id=opportunity_id, status=INSUFFICIENT_DATA,
            problem_statement=(d.get("problem") or {}).get("statement"),
            critical_unknowns=[], questions=[], what_we_know=[],
            what_we_assume=value_hypotheses + monetization_hypotheses,
            what_we_dont_know=d.get("unknowns") or [],
            reasons=["Aucun fait etabli dans le dossier : aucune question n'est fabriquee."],
        )

    # --- audit the dossier against what a decision requires ------------------
    critical_unknowns: List[CriticalUnknown] = []
    questions: List[ValidationQuestion] = []
    counter = 0

    for index, criterion in enumerate(DECISION_CRITERIA, start=1):
        coverage, pointer, strength = criterion.coverage(d)
        priority = _priority(criterion.critical, coverage, strength)
        unknown_id = "U{:03d}".format(index)

        if criterion.critical:
            critical_unknowns.append(CriticalUnknown(
                id=unknown_id, label=criterion.label, criterion_id=criterion.id,
                coverage=coverage, priority=priority, why=criterion.why,
                partial_evidence=pointer,
            ))

        counter += 1
        questions.append(ValidationQuestion(
            id="Q{:03d}".format(counter),
            question=criterion.question,
            source_type=SOURCE_CRITERION,
            related_unknown=criterion.label,
            related_hypothesis=None,
            priority=priority,
            evidence_required=list(criterion.evidence_required),
            reason=criterion.why if coverage == NOT_ESTABLISHED else
                   "{} Element partiel deja observe : {}".format(criterion.why, pointer),
        ))

    # --- questions derived from the dossier's own hypotheses -----------------
    seen_questions = {q.question for q in questions}
    for hypothesis in monetization_hypotheses:
        match = _hypothesis_question(hypothesis.get("model", ""))
        if not match:
            continue
        text, evidence, priority = match
        if text in seen_questions:
            continue
        seen_questions.add(text)
        counter += 1
        questions.append(ValidationQuestion(
            id="Q{:03d}".format(counter), question=text,
            source_type=SOURCE_HYPOTHESIS, related_unknown=None,
            related_hypothesis=hypothesis.get("model"), priority=priority,
            evidence_required=list(evidence),
            reason="Hypothese de monetisation issue du dossier, non verifiee.",
            source_articles=list(hypothesis.get("sources") or []),
        ))

    for hypothesis in value_hypotheses:
        match = _hypothesis_question(hypothesis.get("claim", ""))
        if not match:
            continue
        text, evidence, priority = match
        if text in seen_questions:
            continue
        seen_questions.add(text)
        counter += 1
        questions.append(ValidationQuestion(
            id="Q{:03d}".format(counter), question=text,
            source_type=SOURCE_HYPOTHESIS, related_unknown=None,
            related_hypothesis=hypothesis.get("claim"), priority=priority,
            evidence_required=list(evidence),
            reason="Hypothese de valeur issue du dossier, non verifiee.",
            source_articles=[hypothesis["source"]] if hypothesis.get("source") else [],
        ))

    # --- unknowns the dossier declared that no criterion already covers ------
    # Matching on the first words was too loose: "cout d'acquisition client"
    # (a marketing question) was silently swallowed by "cout de resolution"
    # (an engineering question), and the declared unknown vanished without
    # ever producing a question. Require the criterion label to actually be
    # contained in the declared unknown.
    covered_labels = [c.label.lower() for c in DECISION_CRITERIA]
    for declared in d.get("unknowns") or []:
        lowered = declared.lower()
        if any(label in lowered or lowered in label for label in covered_labels):
            continue
        counter += 1
        questions.append(ValidationQuestion(
            id="Q{:03d}".format(counter),
            question="Quelles donnees publiques permettraient d'etablir : {} ?".format(declared),
            source_type=SOURCE_UNKNOWN, related_unknown=declared,
            related_hypothesis=None, priority=LOW,
            evidence_required=["PUBLIC_DATA", "OTHER"],
            reason="Inconnue declaree par l'analyse business, sans critere de decision dedie.",
        ))

    notes = []
    if not critical_unknowns:
        notes.append(NO_CRITICAL_UNKNOWNS)

    open_high = [q for q in questions if q.priority == HIGH and q.status == UNVERIFIED]
    status = MORE_EVIDENCE_REQUIRED if open_high else READY_FOR_EXPERIMENT

    return InvestigationPlan(
        opportunity_id=opportunity_id, status=status,
        problem_statement=(d.get("problem") or {}).get("statement"),
        critical_unknowns=critical_unknowns, questions=questions,
        what_we_know=_what_we_know(d),
        what_we_assume=value_hypotheses + monetization_hypotheses,
        what_we_dont_know=d.get("unknowns") or [],
        notes=notes,
        reasons=["{} question(s) de validation ouverte(s) de priorite HIGH.".format(len(open_high))]
        if open_high else ["Aucune question critique ouverte."],
    )


def render(plan_obj) -> str:
    """Human-readable investigation plan. Reports epistemic state only."""
    p = plan_obj.to_dict() if isinstance(plan_obj, InvestigationPlan) else plan_obj
    out = ["EXPERIMENT / MARKET VALIDATION", ""]

    if p["status"] == BLOCKED:
        out += ["VALIDATION STATUS", "-" * 16, BLOCKED, "",
                "REASON", "-" * 16, p["reasons"][0] if p["reasons"] else ""]
        return "\n".join(out)

    out += ["OPPORTUNITY", "-" * 16, p["opportunity_id"],
            p["problem_statement"] or "(probleme non formule)", "",
            "OBJECTIF", "-" * 16,
            "Determiner ce qui doit encore etre verifie avant experimentation.", ""]

    out += ["CRITICAL UNKNOWNS", "-" * 16]
    if p["critical_unknowns"]:
        for i, u in enumerate(p["critical_unknowns"], start=1):
            out.append("{}. {} [{}]".format(i, u["label"], u["coverage"]))
            out.append("   Priority: {}".format(u["priority"]))
            out.append("   Why: {}".format(u["why"]))
            if u["partial_evidence"]:
                out.append("   Deja observe (partiel): {}".format(u["partial_evidence"]))
    else:
        out.append(NO_CRITICAL_UNKNOWNS)
    out.append("")

    out += ["VALIDATION QUESTIONS", "-" * 16]
    for q in p["questions"]:
        out.append("{} [{}] {}".format(q["id"], q["priority"], q["question"]))
        related = q["related_unknown"] or q["related_hypothesis"] or "-"
        out.append("   Related to: {}".format(related))
        out.append("   Evidence required: {}".format(", ".join(q["evidence_required"])))
        out.append("   Status: {}".format(q["status"]))
    out.append("")

    steps = plan_obj.investigation_steps() if isinstance(plan_obj, InvestigationPlan) else []
    if steps:
        out += ["INVESTIGATION PLAN", "-" * 16]
        for i, q in enumerate(steps, start=1):
            out.append("STEP {} ({}) {}".format(i, q.priority, q.question))
        out.append("")

    out += ["WHAT WE KNOW", "-" * 16]
    seen = set()
    for fact in p["what_we_know"]:
        if fact["claim"] in seen:
            continue
        seen.add(fact["claim"])
        out.append("- {} (source: {})".format(fact["claim"], fact["source"]))
    out.append("")

    out += ["WHAT WE ASSUME", "-" * 16]
    for h in p["what_we_assume"]:
        label = h.get("claim") or h.get("model")
        out.append("- [HYPOTHESE] {}".format(label))
    if not p["what_we_assume"]:
        out.append("(aucune)")
    out.append("")

    out += ["WHAT WE DON'T KNOW", "-" * 16]
    for u in p["what_we_dont_know"]:
        out.append("- {}".format(u))
    out.append("")

    out += ["VALIDATION STATUS", "-" * 16, p["status"]]
    if p["notes"]:
        out += ["", "NOTES", "-" * 16] + ["- " + n for n in p["notes"]]
    return "\n".join(out)
