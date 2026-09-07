"""Research / Evidence Acquisition Engine (V1, deterministic).

Experiment Validation produces questions. This module turns each question
into a search strategy, runs it against real sources, and extracts ONLY
what those sources literally say.

    QUESTION -> SEARCH STRATEGY -> SEARCH -> SOURCES
             -> EXTRACTED EVIDENCE -> EVIDENCE QUALITY

ANTI-HALLUCINATION -- the rule this whole module is built to enforce.
Evidence is EXTRACTIVE ONLY. A claim is supported only when a verbatim
span of the source text supports it, and that exact span is stored
alongside the claim. From a page saying "our software costs CHF 49/month"
this module may record:

    FACT: cette source affiche un prix ("CHF 49/month")

and may NEVER record "customers are numerous", "customers are satisfied"
or "the market is worth X" -- none of those strings are in the source.
`assert_verbatim()` enforces this mechanically on every finding.

ABSENCE OF EVIDENCE IS NOT EVIDENCE OF ABSENCE. Searching and finding
nothing yields CLAIM_NOT_SUPPORTED, which means "we did not find it" --
never "it is false". The related unknown stays UNKNOWN. This is the
UNKNOWN != FALSE rule applied at the search layer, and it is tested.

NO SEARCH IS EVER SIMULATED. `execute()` requires an explicit search
backend; without one the plan is returned with status NOT_EXECUTED.
Claiming a search happened when it did not is itself a hallucination.

NO LLM HERE. A later layer may read these findings; it may never create
one.

Chapter 9 (evidence_update) consumes `ResearchFinding` objects: this
module reports what was found, and never decides how a dossier's unknowns
should move -- that is Chapter 9's responsibility.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from agents.evidence_engine import (
    content_words,
    DEFAULT_SOURCE_QUALITY,
    MIN_SHARED_CONTENT_WORDS,
    SOURCE_QUALITY_WEIGHTS,
)
# _STOPWORDS is reused deliberately rather than duplicated: the project has
# one stopword list, and a second copy would drift out of sync.
from agents.evidence_engine import _STOPWORDS

# --- Outcome vocabulary ------------------------------------------------------

SOURCE_FOUND = "SOURCE_FOUND"
SOURCE_RELEVANT = "SOURCE_RELEVANT"
EVIDENCE_EXTRACTED = "EVIDENCE_EXTRACTED"
CLAIM_SUPPORTED = "CLAIM_SUPPORTED"
CLAIM_NOT_SUPPORTED = "CLAIM_NOT_SUPPORTED"

NOT_EXECUTED = "NOT_EXECUTED"
EXECUTED = "EXECUTED"
NO_SOURCE_FOUND = "NO_SOURCE_FOUND"
INCONCLUSIVE = "INCONCLUSIVE"
# Sources came back, but not one shares a single content word with the
# reference text -- so the comparison itself never really operated. Two
# causes look identical here: a language mismatch (French claim vs English
# sources) or a total topic mismatch (the backend returned nothing even
# vaguely on subject). Reporting either as "no evidence" would state an
# epistemic conclusion for a mechanical failure: the system would be wrong
# about WHY it does not know. Named after what it DETECTS (no shared
# vocabulary), not after one of its possible causes -- on real data it
# fires mostly for topic mismatch, so calling it LANGUAGE_MISMATCH would
# itself be a false label.
UNASSESSABLE_NO_COMMON_VOCABULARY = "EVIDENCE_UNASSESSABLE_NO_COMMON_VOCABULARY"

_WORD = re.compile(r"[a-zA-Z][a-zA-Z'-]+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")

MAX_QUERY_TERMS = 5

# Share of the PROBLEM STATEMENT's content words that one sentence of a
# source must cover for that source to be examined at all. Local to this
# module on purpose: it governs the asymmetric comparison (short statement
# vs long document) that only happens here. evidence_engine.MIN_RELEVANCE
# keeps governing the four symmetric text-to-text comparisons elsewhere,
# and is deliberately NOT touched.
#
# Calibrated, not chosen: on the audit's fixtures plus three adversarial
# ones, 0.30 is the widest gap between the lowest genuinely relevant source
# (0.3077) and the highest irrelevant one (0.2308, a "kitchen-sink" digest).
# Anything above 0.3077 starts rejecting real sources; anything at or below
# 0.2308 starts admitting the digest.
MIN_PROBLEM_COVERAGE = 0.30

# Phrasing artefacts of a problem statement, not its subject. Measured on a
# real run: "Users keep asking for automated financial report exports..."
# produced the query "users keep asking automated financial", which searches
# for the sentence's grammar instead of its topic.
QUERY_STOPWORDS = {
    "users", "user", "keep", "keeps", "asking", "asks", "because", "make",
    "makes", "getting", "gets", "want", "wants", "need", "needs", "people",
    "someone", "something", "thing", "things", "really", "actually",
}

# Zero-width and control characters come back from real web sources; they
# pollute stored excerpts and break console output.
_INVISIBLE = re.compile(r"[​-‏‪-‮﻿\x00-\x08\x0b\x0c\x0e-\x1f]")


class HallucinatedEvidence(RuntimeError):
    """Raised when a claim's supporting excerpt is not verbatim in its source."""


# --- Search strategy ---------------------------------------------------------
# Each evidence type maps to (query suffix, verbatim markers that would
# support the claim). A marker must literally appear in the source text --
# that is what makes the support check mechanical rather than interpretive.

EVIDENCE_STRATEGY: Dict[str, Dict[str, object]] = {
    "PRICING": {
        "suffix": "pricing per month",
        "markers": ("$", "€", "chf", "/month", "per month", "/mo", "pricing", "price", "subscription"),
        "claim": "une source affiche un prix ou un abonnement pour ce type de solution",
    },
    "COMPETITOR": {
        "suffix": "alternative tool",
        "markers": ("alternative to", "vs ", "competitor", "we built", "we launched", "our tool"),
        "claim": "une source mentionne une solution concurrente existante",
    },
    "MARKET_DATA": {
        "suffix": "market size report",
        "markers": ("market size", "billion", "million", "% of companies", "market is expected"),
        "claim": "une source publie une donnee de marche chiffree",
    },
    "SURVEY": {
        "suffix": "survey respondents",
        "markers": ("survey", "respondents", "% of", "we asked", "poll"),
        "claim": "une source rapporte une enquete quantifiee",
    },
    "PUBLIC_DATA": {
        "suffix": "statistics dataset",
        "markers": ("dataset", "statistics", "census", "official data", "report shows"),
        "claim": "une source publique chiffre le phenomene",
    },
    "USER_BEHAVIOR": {
        "suffix": "how long it takes",
        "markers": ("hours", "days", "every week", "every month", "takes me", "spend"),
        "claim": "une source decrit le temps ou l'effort reellement consacre",
    },
    "CUSTOMER_SIGNAL": {
        "suffix": "customers paying",
        "markers": ("customers", "paying", "we pay", "signed up", "churn"),
        "claim": "une source atteste de clients payants",
    },
    "COMMUNITY": {
        "suffix": "discussion",
        "markers": ("anyone else", "we have the same", "same problem", "+1"),
        "claim": "une source communautaire rapporte le meme probleme",
    },
    "JOB_POSTING": {
        "suffix": "hiring role",
        "markers": ("hiring", "we are looking for", "job description", "salary"),
        "claim": "une offre d'emploi revele le besoin",
    },
    "TECHNICAL": {
        "suffix": "implementation constraints",
        "markers": ("api", "integration", "limitation", "does not support", "workaround"),
        "claim": "une source documente une contrainte technique",
    },
    "REGULATORY": {
        "suffix": "regulation compliance",
        "markers": ("regulation", "compliance", "directive", "law", "gdpr"),
        "claim": "une source mentionne une contrainte reglementaire",
    },
    "OTHER": {
        "suffix": "",
        "markers": (),
        "claim": "une source apporte un element sur ce point",
    },
}


@dataclass
class SearchStrategy:
    question_id: str
    query: str
    evidence_type: str
    expected_claim: str
    markers: List[str]

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "query": self.query,
            "evidence_type": self.evidence_type,
            "expected_claim": self.expected_claim,
            "markers": self.markers,
        }


@dataclass
class ResearchFinding:
    """One source examined for one question. Always carries its provenance."""
    question_id: str
    query: str
    evidence_type: str
    source: str
    url: str
    title: str
    publication_date: Optional[str]
    retrieved_at: str
    source_type: str
    status: str
    excerpt: Optional[str] = None
    claim: Optional[str] = None
    confidence: float = 0.0
    matched_markers: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "query": self.query,
            "evidence_type": self.evidence_type,
            "source": self.source,
            "url": self.url,
            "title": self.title,
            "publication_date": self.publication_date,
            "retrieved_at": self.retrieved_at,
            "source_type": self.source_type,
            "status": self.status,
            "excerpt": self.excerpt,
            "claim": self.claim,
            "confidence": round(self.confidence, 3),
            "matched_markers": self.matched_markers,
        }


@dataclass
class QuestionResearch:
    question_id: str
    question: str
    related_unknown: Optional[str]
    related_hypothesis: Optional[str]
    priority: str
    strategies: List[SearchStrategy]
    findings: List[ResearchFinding] = field(default_factory=list)
    outcome: str = NOT_EXECUTED
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "question": self.question,
            "related_unknown": self.related_unknown,
            "related_hypothesis": self.related_hypothesis,
            "priority": self.priority,
            "strategies": [s.to_dict() for s in self.strategies],
            "findings": [f.to_dict() for f in self.findings],
            "outcome": self.outcome,
            "notes": self.notes,
        }


@dataclass
class ResearchPlan:
    opportunity_id: str
    status: str
    questions: List[QuestionResearch]
    # carried so execute() can judge relevance against the actual problem
    # instead of being handed a looser list of terms by the caller
    problem_statement: Optional[str] = None
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "opportunity_id": self.opportunity_id,
            "status": self.status,
            "problem_statement": self.problem_statement,
            "questions": [q.to_dict() for q in self.questions],
            "notes": self.notes,
        }

    def all_findings(self) -> List[ResearchFinding]:
        return [f for q in self.questions for f in q.findings]


def _query_terms(problem_statement: Optional[str]) -> List[str]:
    """Significant words of the problem, unstemmed -- a search engine needs
    real words, not the stems the Evidence Engine compares on."""
    if not problem_statement:
        return []
    seen = []
    for word in _WORD.findall(problem_statement.lower()):
        if word in _STOPWORDS or word in QUERY_STOPWORDS or len(word) <= 3 or word in seen:
            continue
        seen.append(word)
    return seen[:MAX_QUERY_TERMS]


def build_strategies(question: dict, problem_statement: Optional[str]) -> List[SearchStrategy]:
    terms = _query_terms(problem_statement)
    strategies = []
    for evidence_type in question.get("evidence_required") or ["OTHER"]:
        spec = EVIDENCE_STRATEGY.get(evidence_type, EVIDENCE_STRATEGY["OTHER"])
        query = " ".join(terms + [str(spec["suffix"])]).strip()
        strategies.append(SearchStrategy(
            question_id=question["id"], query=query, evidence_type=evidence_type,
            expected_claim=str(spec["claim"]), markers=list(spec["markers"]),
        ))
    return strategies


def build_research_plan(investigation_plan, only_priorities=("HIGH",)) -> ResearchPlan:
    """Turn an investigation plan into searchable strategies.

    Defaults to HIGH questions only: research effort goes where the
    uncertainty actually changes the decision.
    """
    p = investigation_plan.to_dict() if hasattr(investigation_plan, "to_dict") else investigation_plan

    if p.get("status") == "BLOCKED":
        return ResearchPlan(
            opportunity_id=p.get("opportunity_id", "unknown"), status="BLOCKED",
            questions=[], notes=["Investigation plan is blocked: no research is planned."],
        )

    questions = []
    for question in p.get("questions") or []:
        if only_priorities and question["priority"] not in only_priorities:
            continue
        questions.append(QuestionResearch(
            question_id=question["id"], question=question["question"],
            related_unknown=question.get("related_unknown"),
            related_hypothesis=question.get("related_hypothesis"),
            priority=question["priority"],
            strategies=build_strategies(question, p.get("problem_statement")),
        ))

    return ResearchPlan(
        opportunity_id=p.get("opportunity_id", "unknown"),
        status=NOT_EXECUTED, questions=questions,
        problem_statement=p.get("problem_statement"),
        notes=["Aucune recherche n'a encore ete executee."] if questions else ["Aucune question a rechercher."],
    )


def assert_verbatim(excerpt: str, source_text: str) -> None:
    """Mechanical anti-hallucination check: the excerpt MUST come from the
    source, character for character."""
    if excerpt not in source_text:
        raise HallucinatedEvidence(
            "excerpt is not verbatim in its source: {!r}".format(excerpt[:80])
        )


def _problem_coverage(problem_words: set, sentence_words: set) -> tuple[float, set]:
    """How much of the PROBLEM does this sentence cover?

    The denominator is the problem statement, which is constant across
    every source examined. That is the whole point: unlike a Jaccard, the
    result cannot be diluted by how much else the source happens to say.
    """
    shared = problem_words & sentence_words
    return len(shared) / len(problem_words), shared


def _relevant(source: dict, problem_statement: Optional[str]) -> bool:
    """Is this source actually about the problem?

    Coverage of the problem statement by the source's BEST SINGLE SENTENCE.
    Two deliberate departures from evidence_engine.relevance(), each fixing
    a defect measured on real data -- and each confined to this module,
    because the other four callers of relevance() compare texts of
    comparable length, where a symmetric Jaccard is the correct tool.

    1. COVERAGE, NOT JACCARD. relevance() divides by the UNION of both
       vocabularies. Comparing a 13-word problem statement against real web
       documents of 78 to 933 distinct content words, the score is bounded
       by 13/|document|: past roughly 108 distinct words NO source can
       reach the 0.12 threshold whatever its subject. Measured: 0 relevant
       sources out of 37 on a live run, while a SHORT off-topic page
       ("Financial reports are important for firms.") passed at 0.1250 --
       the metric was ranking brevity, not topicality, and got both
       directions wrong at once. Dividing by the problem statement removes
       the length term entirely.

    2. PER-SENTENCE WINDOW. Coverage over the whole document alone is worse
       than what it replaces: a weekly digest mentioning every reference
       word across unrelated paragraphs scored 0.77, above every genuinely
       relevant source. Requiring the words to co-occur in ONE sentence is
       what makes coverage safe -- the same digest drops to 0.23.

    The >= 2 shared words floor is kept unchanged: it is an independent
    guard, and it is what stops a source sharing a single generic word.

    Still a filter, never a proof. A relevant source only becomes evidence
    after Evidence Update's own admissibility rules, which are untouched.
    """
    if not problem_statement:
        return False
    problem_words = content_words({"title": problem_statement, "text": ""})
    if not problem_words:
        return False

    text = "{}. {}".format(source.get("title", ""), source.get("text", ""))
    for sentence in _SENTENCE_SPLIT.split(text):
        if len(sentence.strip()) < 10:
            continue
        coverage, shared = _problem_coverage(
            problem_words, content_words({"title": sentence, "text": ""}))
        if coverage >= MIN_PROBLEM_COVERAGE and len(shared) >= MIN_SHARED_CONTENT_WORDS:
            return True
    return False


def _extract_supporting_excerpt(source_text: str, markers: List[str]):
    """Return (sentence, matched_markers) for the sentence carrying the MOST
    literal markers. No marker anywhere -> nothing extracted.

    Taking the FIRST matching sentence was measured to pick the title
    ("FinReport pricing." -- one weak marker) over the actual evidence
    ("Our software costs CHF 49/month" -- two markers). Verbatim but
    uninformative is still a bad excerpt.
    """
    best_sentence = None
    best_matched: List[str] = []
    for sentence in _SENTENCE_SPLIT.split(source_text):
        sentence = sentence.strip()
        if len(sentence) < 10:
            continue
        lowered = sentence.lower()
        matched = [m for m in markers if m in lowered]
        if len(matched) > len(best_matched) or (
            len(matched) == len(best_matched) and matched
            and best_sentence and len(sentence) > len(best_sentence)
        ):
            best_sentence, best_matched = sentence, matched
    if best_matched:
        return best_sentence, best_matched
    return None, []


def _reference_cannot_match(reference: Optional[str], findings) -> bool:
    """True when the reference text shares NO content word with ANY source.

    Deliberately strict: a genuine "we searched and found nothing relevant"
    normally still shares some vocabulary with at least one result. Zero
    overlap across every source points at the comparison itself, not at the
    evidence.
    """
    if not reference:
        return True
    reference_words = content_words({"title": reference, "text": ""})
    if not reference_words:
        return True
    for finding in findings:
        source_words = content_words({
            "title": finding.title or "", "text": finding.excerpt or ""})
        if reference_words & source_words:
            return False
    return True


def _confidence(platform: str, matched: List[str]) -> float:
    """Source quality x number of literal markers, capped well below 1.

    A single source never yields high confidence: corroboration is the
    Evidence Quality Gate's job, not this module's.
    """
    base = SOURCE_QUALITY_WEIGHTS.get(platform, DEFAULT_SOURCE_QUALITY)
    return round(min(0.75, base * (0.5 + 0.25 * min(len(matched), 2))), 3)


def execute(plan: ResearchPlan, search_fn: Optional[Callable] = None,
            limit: int = 5, problem_statement: Optional[str] = None) -> ResearchPlan:
    """Run the plan against a real search backend.

    `search_fn(query, limit) -> list[article dict]` is injected: the module
    never invents a backend, and without one it honestly reports
    NOT_EXECUTED instead of pretending a search happened.
    """
    if plan.status == "BLOCKED":
        return plan
    if search_fn is None:
        plan.notes.append("Aucun backend de recherche fourni : rien n'a ete recherche.")
        plan.status = NOT_EXECUTED
        return plan

    retrieved_at = datetime.now(timezone.utc).isoformat()
    # a note saying "nothing has been searched yet" must not survive a real
    # run: the output would state EXECUTED and deny it two lines below
    plan.notes = [n for n in plan.notes if "n'a encore ete executee" not in n]

    for question in plan.questions:
        for strategy in question.strategies:
            try:
                sources = search_fn(strategy.query, limit) or []
            except Exception as exc:  # a failing backend must not fabricate results
                question.notes.append("Recherche echouee pour {} : {}".format(strategy.query, exc))
                continue

            for source in sources:
                source_text = _INVISIBLE.sub("", "{}. {}".format(
                    source.get("title", ""), source.get("text", "")))
                finding = ResearchFinding(
                    question_id=question.question_id, query=strategy.query,
                    evidence_type=strategy.evidence_type,
                    source=source.get("source") or source.get("platform", "unknown"),
                    url=source.get("url", ""), title=source.get("title", ""),
                    publication_date=source.get("date"), retrieved_at=retrieved_at,
                    source_type=source.get("platform", "unknown"), status=SOURCE_FOUND,
                )

                is_relevant = _relevant(source, problem_statement or plan.problem_statement)
                if is_relevant:
                    finding.status = SOURCE_RELEVANT

                # A source must be about THIS problem before any of its
                # sentences can support a claim about it. Without this gate a
                # Kubernetes issue containing the word "pricing" was being
                # recorded as evidence that this problem has a market price --
                # the exact lexical false positive this project exists to
                # prevent, reintroduced one layer higher.
                excerpt, matched = (
                    _extract_supporting_excerpt(source_text, strategy.markers)
                    if is_relevant else (None, [])
                )
                if excerpt:
                    # the claim is only ever attached to a span that is
                    # provably in the source -- checked, not trusted
                    assert_verbatim(excerpt, source_text)
                    finding.excerpt = excerpt
                    finding.matched_markers = matched
                    finding.claim = strategy.expected_claim
                    finding.status = CLAIM_SUPPORTED
                    finding.confidence = _confidence(finding.source_type, matched)
                else:
                    finding.status = (
                        CLAIM_NOT_SUPPORTED if finding.status == SOURCE_RELEVANT else SOURCE_FOUND
                    )

                question.findings.append(finding)

        supported = [f for f in question.findings if f.status == CLAIM_SUPPORTED]
        reference = problem_statement or plan.problem_statement
        if supported:
            question.outcome = CLAIM_SUPPORTED
        elif question.findings and not any(f.status == SOURCE_RELEVANT for f in question.findings) \
                and _reference_cannot_match(reference, question.findings):
            # every source was rejected as irrelevant AND the reference text
            # shares no vocabulary at all with any of them: that is a broken
            # comparison, not an absence of evidence.
            question.outcome = UNASSESSABLE_NO_COMMON_VOCABULARY
            question.notes.append(
                "DIAGNOSTIC : aucune source examinee ne partage le moindre mot de contenu "
                "avec le texte de reference (incompatibilite de langue, ou requete ayant "
                "ramene des sources hors sujet). Ce n'est PAS une absence de preuve : la "
                "comparaison n'a pas pu operer. L'inconnue reste inconnue."
            )
        elif question.findings:
            # searched, found sources, none of them literally support the claim.
            # This means "not found", NOT "false" -- the unknown stays unknown.
            question.outcome = CLAIM_NOT_SUPPORTED
            question.notes.append(
                "Aucune source trouvee ne soutient litteralement la proposition. "
                "Cela ne prouve pas le contraire : l'inconnue reste INCONNUE."
            )
        else:
            question.outcome = NO_SOURCE_FOUND
            question.notes.append(
                "Aucune source trouvee. Absence de preuve n'est pas preuve d'absence."
            )

    plan.status = EXECUTED
    return plan


def default_search_backend():
    """Search backend built on the project's existing, key-free collectors
    (Hacker News Algolia + GitHub search). Returns None if unavailable.

    Kept out of `execute()` on purpose: the caller decides whether a real
    network search happens.
    """
    from agents.collectors import github_collector, hackernews_collector
    from agents.collectors.base import CollectorError

    def search(query: str, limit: int = 5) -> List[dict]:
        results: List[dict] = []
        for collector, kwargs in (
            (hackernews_collector.collect, {"query": query, "limit": limit}),
            (github_collector.collect, {"query": query, "limit": limit}),
        ):
            try:
                results.extend(collector(**kwargs))
            except CollectorError:
                continue  # a dead source is not a reason to invent results
        return results

    return search


def render(plan) -> str:
    p = plan.to_dict() if isinstance(plan, ResearchPlan) else plan
    out = ["RESEARCH / EVIDENCE ACQUISITION", ""]

    if p["status"] == "BLOCKED":
        return "\n".join(out + ["STATUS", "-" * 16, "BLOCKED", p["notes"][0] if p["notes"] else ""])

    out += ["OPPORTUNITY", "-" * 16, p["opportunity_id"], "",
            "STATUS", "-" * 16, p["status"], ""]

    for question in p["questions"]:
        out.append("{} [{}] {}".format(question["question_id"], question["priority"], question["question"]))
        out.append("   Related to: {}".format(
            question["related_unknown"] or question["related_hypothesis"] or "-"))
        for strategy in question["strategies"]:
            out.append("   QUERY ({}): {}".format(strategy["evidence_type"], strategy["query"]))
        out.append("   OUTCOME: {}".format(question["outcome"]))

        supported = [f for f in question["findings"] if f["status"] == CLAIM_SUPPORTED]
        for finding in supported[:3]:
            out.append("   [{}] {}".format(finding["status"], finding["claim"]))
            out.append("      extrait litteral : \"{}\"".format((finding["excerpt"] or "")[:120]))
            out.append("      source : {} | {} | {}".format(
                finding["source_type"], finding["publication_date"], finding["url"][:70]))
            out.append("      confiance : {}".format(finding["confidence"]))
        if not supported and question["findings"]:
            out.append("   Aucune source ne soutient litteralement la proposition.")
        for note in question["notes"]:
            out.append("   NOTE: {}".format(note))
        out.append("")

    if p["notes"]:
        out += ["NOTES", "-" * 16] + ["- " + n for n in p["notes"]]
    return "\n".join(out)
