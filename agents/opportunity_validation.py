"""Opportunity Validation Engine.

The Evidence Quality Gate asks "is there ENOUGH good evidence?".
This module asks a different question, one nobody was asking before it
existed: "does that evidence describe ONE coherent problem -- and which?"

Why it is needed (measured on this project's own data, not assumed):
the clustering step is a union-find, so A-B and B-C put A and C in the
same cluster even when A and C share nothing. The demo cluster that the
system happily validated at OPPORTUNITE_FORTE 97.0 has only 54% pairwise
density -- almost half its members are held together by transitivity
alone. Nothing downstream ever checked whether the assembled pile
actually describes a single problem.

Mechanism: a coherent cluster has a CORE of content words shared by most
of its members. Measured on real cases here:
  - coherent (manual financial reporting) -> core {automat, excel,
    financial, report}, mean coverage 75%
  - the AI lexical trap (Seed/DeepSeek/Vomit/Huzzah/TigerBeetle) -> core
    EMPTY, coverage 0% -- detected perfectly
  - drift (invoice reconciliation mixed in) -> core unchanged, but the
    intruder drops to 25% coverage, so it is named as an outlier rather
    than destroying the whole cluster

Pairwise density was tried first and rejected as the primary criterion:
54% on a genuinely coherent cluster would have produced false alarms. It
is kept as a reported secondary indicator only.

Known boundary: below MIN_MEMBERS_FOR_VERDICT members, "present in >=50%
of members" degenerates (with 2 members it means "present in one of
them"), so the module returns INDETERMINABLE rather than a verdict it
cannot support. Saying "I don't know" is a valid output (brief section 18).

The problem statement produced here is EXTRACTIVE and traceable: the
module picks a real sentence from a real source article and records which
one. It never writes a sentence it has not read. This matters beyond
honesty -- it keeps this layer deterministic, so that any later
interpretive/generative layer (Business Analysis) only ever runs on
material that has already been proven coherent.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Optional

from agents.evidence_engine import (
    MIN_RELEVANCE,
    MIN_SHARED_CONTENT_WORDS,
    content_words,
    relevance,
)

# A word belongs to the cluster's "core" if at least this share of members use it.
CORE_TERM_MIN_SHARE = 0.5
# Below this many members, the core-term measure is not meaningful.
MIN_MEMBERS_FOR_VERDICT = 3
# A member covering less of the core than this is flagged as an outlier.
OUTLIER_COVERAGE = 0.35
# Mean coverage required to call a cluster coherent outright.
COHERENT_MEAN_COVERAGE = 0.5

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")

# Audience markers are extracted, never inferred. If none appear in the
# evidence, the answer is "unknown" -- not a guess.
# "consultant" was deliberately removed: in "we pay a reporting consultant
# because doing it manually is too expensive", the consultant is the current
# WORKAROUND, not the audience that suffers. Matching it conflated the two.
_AUDIENCE_PATTERNS = [
    re.compile(r"\b((?:accounts payable|finance|accounting|hr|sales|marketing|support|ap|dev(?:ops)?)\s+team)\b"),
    re.compile(r"\b(small business(?:es)?|smbs?|startups?|freelancers?|enterprises?)\b"),
    re.compile(r"\bour\s+([a-z]+\s+team)\b"),
]

# Things this module structurally cannot determine. Business Analysis is
# the layer that would address them -- naming them keeps the gap explicit
# instead of letting a high score imply they were checked.
_STRUCTURAL_UNKNOWNS = [
    "taille du marche",
    "modele economique",
    "concurrence existante",
    "disposition a payer",
]


@dataclass
class ValidationResult:
    cluster_id: str
    verdict: str
    core_terms: list[str]
    mean_coverage: float
    coverage_by_article: dict
    outliers: list[str]
    pair_density: float
    problem_statement: Optional[str]
    problem_statement_source_id: Optional[str]
    statement_confidence: str
    audience_terms: list[str]
    audience_confidence: str
    unknowns: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "cluster_id": self.cluster_id,
            "verdict": self.verdict,
            "coherence": {
                "core_terms": self.core_terms,
                "mean_coverage": round(self.mean_coverage, 3),
                "coverage_by_article": {k: round(v, 3) for k, v in self.coverage_by_article.items()},
                "outliers": self.outliers,
                "pair_density": round(self.pair_density, 3),
            },
            "problem": {
                "statement": self.problem_statement,
                "statement_source_article_id": self.problem_statement_source_id,
                "extraction_method": "extractive",
                "confidence": self.statement_confidence,
            },
            "audience": {
                "terms": self.audience_terms,
                "confidence": self.audience_confidence,
            },
            "unknowns": self.unknowns,
            "reasons": self.reasons,
        }


def _core_terms(articles: list[dict]) -> list[str]:
    counts: Counter = Counter()
    for article in articles:
        counts.update(content_words(article))
    threshold = max(2, CORE_TERM_MIN_SHARE * len(articles))
    return sorted(word for word, n in counts.items() if n >= threshold)


def _coverage(article: dict, core: list[str]) -> float:
    if not core:
        return 0.0
    words = content_words(article)
    return sum(1 for term in core if term in words) / len(core)


def _pair_density(articles: list[dict]) -> float:
    if len(articles) < 2:
        return 0.0
    linked = total = 0
    for i, a in enumerate(articles):
        for b in articles[i + 1:]:
            total += 1
            score, shared = relevance(a, b)
            if score >= MIN_RELEVANCE and len(shared) >= MIN_SHARED_CONTENT_WORDS:
                linked += 1
    return linked / total if total else 0.0


def _extract_statement(articles: list[dict], core: list[str],
                        pain_article_ids: Optional[set] = None) -> tuple[Optional[str], Optional[str]]:
    """Pick the real sentence that best states the problem. Never generates text.

    Ranking, in order:
      1. how many core terms the sentence covers;
      2. whether it comes from a DOULEUR (pain) testimony -- someone
         describing what they suffer states the problem better than a job
         ad or a product launch does;
      3. how descriptive the sentence is (content-word count).

    Rule 3 replaces an earlier "prefer the shortest sentence" tie-break,
    which was measured to pick "Hiring: Financial Reporting Analyst" (a job
    posting title) over "Every Monday I spend half my day manually
    compiling financial reports..." -- short titles beat real descriptions.
    """
    if not core:
        return None, None

    pain_article_ids = pain_article_ids or set()
    best = None  # (core_hits, is_pain, richness, sentence, article_id)

    for article in articles:
        blob = f"{article.get('title', '')}. {article.get('text', '')}"
        is_pain = article["id"] in pain_article_ids
        for sentence in _SENTENCE_SPLIT.split(blob):
            sentence = sentence.strip()
            if len(sentence) < 15:
                continue
            words = content_words({"title": sentence, "text": ""})
            hits = sum(1 for term in core if term in words)
            if hits == 0:
                continue
            candidate = (hits, is_pain, len(words), sentence, article["id"])
            if best is None or candidate[:3] > best[:3]:
                best = candidate

    if best is None:
        return None, None
    return best[3], best[4]


def _extract_audience(articles: list[dict]) -> tuple[list[str], str]:
    hits: dict[str, set] = {}
    for article in articles:
        blob = f"{article.get('title', '')} {article.get('text', '')}".lower()
        for pattern in _AUDIENCE_PATTERNS:
            for match in pattern.findall(blob):
                term = match if isinstance(match, str) else match[0]
                hits.setdefault(term.strip(), set()).add(article["id"])

    if not hits:
        return [], "unknown"

    terms = sorted(hits, key=lambda t: (-len(hits[t]), t))
    corroborated = max(len(ids) for ids in hits.values())
    confidence = "medium" if corroborated >= 2 else "low"
    return terms[:5], confidence


def validate(cluster_id: str, evidence_items: list[dict], article_lookup: dict) -> ValidationResult:
    """Judge whether an assembled body of evidence describes one problem."""
    articles = [
        article_lookup[e["source_article_id"]]
        for e in evidence_items
        if e["source_article_id"] in article_lookup
    ]

    core = _core_terms(articles) if articles else []
    coverage = {a["id"]: _coverage(a, core) for a in articles}
    mean_coverage = sum(coverage.values()) / len(coverage) if coverage else 0.0
    outliers = sorted(aid for aid, c in coverage.items() if c < OUTLIER_COVERAGE)
    density = _pair_density(articles)

    pain_article_ids = {
        e["source_article_id"] for e in evidence_items if e.get("evidence_type") == "DOULEUR"
    }
    statement, statement_source = _extract_statement(articles, core, pain_article_ids)
    audience_terms, audience_confidence = _extract_audience(articles)

    reasons: list[str] = []
    if len(articles) < MIN_MEMBERS_FOR_VERDICT:
        verdict = "INDETERMINABLE"
        reasons.append(
            f"Seulement {len(articles)} element(s) : en dessous de {MIN_MEMBERS_FOR_VERDICT}, "
            "la mesure de coherence n'est pas fiable. Le systeme ne tranche pas."
        )
    elif not core:
        verdict = "INCOHERENT"
        reasons.append(
            "Aucun terme de contenu partage par la majorite des elements : "
            "ils ne decrivent pas le meme probleme (regroupement lexical fortuit)."
        )
    elif outliers:
        verdict = "AMBIGU"
        reasons.append(
            f"Noyau commun present ({', '.join(core)}), mais {len(outliers)} element(s) "
            f"hors sujet : {', '.join(outliers)}."
        )
    elif mean_coverage >= COHERENT_MEAN_COVERAGE:
        verdict = "COHERENT"
        reasons.append(
            f"Tous les elements partagent le noyau ({', '.join(core)}), "
            f"couverture moyenne {mean_coverage:.0%}."
        )
    else:
        verdict = "AMBIGU"
        reasons.append(
            f"Noyau present mais faiblement partage (couverture moyenne {mean_coverage:.0%})."
        )

    statement_confidence = "low"
    if verdict == "COHERENT" and statement:
        statement_confidence = "high"
    elif verdict == "AMBIGU" and statement:
        statement_confidence = "medium"

    unknowns = list(_STRUCTURAL_UNKNOWNS)
    if audience_confidence == "unknown":
        unknowns.insert(0, "audience concernee")

    return ValidationResult(
        cluster_id=cluster_id,
        verdict=verdict,
        core_terms=core,
        mean_coverage=mean_coverage,
        coverage_by_article=coverage,
        outliers=outliers,
        pair_density=density,
        problem_statement=statement,
        problem_statement_source_id=statement_source,
        statement_confidence=statement_confidence,
        audience_terms=audience_terms,
        audience_confidence=audience_confidence,
        unknowns=unknowns,
        reasons=reasons,
    )
