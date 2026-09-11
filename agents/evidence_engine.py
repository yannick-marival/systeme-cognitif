"""Evidence Engine.

Turns an opportunity candidate (produced by the Opportunity Engine) into a
set of structured, traceable evidence items.

Core rule (brief sections 6-9): lexical similarity is not semantic
similarity. Two articles that merely share generic words like "ai",
"agent" or "business" are NOT evidence of the same problem. Only articles
that share concrete *content* words -- the nouns/verbs describing the
actual situation -- are linked as evidence.

Independence rule (brief section 9): near-duplicate articles (a press
release and posts that reword it) are collapsed into one "family". Only
one member per family counts as an independent piece of evidence.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher

from agents.opportunity_engine import KEYWORD_CATEGORIES, match_keywords

# Category keywords describe the *type* of signal, not *what* the problem
# is about. They are exactly the words that cause false-positive
# clustering when treated as content, so they are excluded from the
# relevance comparison between articles.
_GENERIC_WORDS = {kw for kws in KEYWORD_CATEGORIES.values() for kw in kws}

_STOPWORDS = _GENERIC_WORDS | {
    "the", "a", "an", "is", "are", "was", "were", "to", "of", "in", "on",
    "for", "and", "or", "our", "it", "its", "this", "that", "with", "via",
    "new", "now", "we", "i", "my", "every", "each", "at", "by", "as", "be",
    "has", "have", "had", "do", "does", "did", "not", "no", "so", "up",
    "out", "if", "than", "then", "us", "their", "them", "they", "there",
    "here", "into", "from", "about", "these", "those", "such", "more",
    "most", "some", "any", "all", "just", "also", "over", "can", "will",
    "would", "could", "should", "using", "other", "right", "still",
    # Generic operational/cadence vocabulary: describes *how often* or
    # *how* something is a chore, not *what* the problem actually is
    # about. Left unfiltered, these words alone caused two genuinely
    # different problems (manual financial reporting vs. manual invoice
    # reconciliation) to look "relevant" to each other purely because
    # both posts mention a team doing a repetitive monthly process.
    "team", "teams", "staff", "month", "months", "monthly", "week",
    "weeks", "weekly", "day", "days", "hour", "hours", "half", "process",
    "processes", "processing", "repetitive", "spend", "spends",
    "spending", "task", "tasks", "take", "takes", "taking", "small",
    # "company"/"companies" duplicate the already-generic "business", and
    # "modern"/"how" are vague filler that carries no subject-matter signal.
    "company", "companies", "modern", "how",
}

_WORD_RE = re.compile(r"[a-z]+")
_SUFFIXES = ("ically", "tion", "ing", "ies", "ied", "ed", "es", "ly", "s")


def _stem(word: str) -> str:
    for suf in _SUFFIXES:
        if suf == "s" and word.endswith("ss"):
            continue  # double-s ending ("business", "process") isn't a plural marker
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            return word[: -len(suf)]
    return word


_STOPWORD_STEMS = {_stem(w) for w in _STOPWORDS}

MIN_SHARED_CONTENT_WORDS = 2
MIN_RELEVANCE = 0.12
DUPLICATE_TEXT_SIMILARITY = 0.6

SOURCE_QUALITY_WEIGHTS = {
    "reddit": 0.9, "forum": 0.85, "github": 0.9, "stackoverflow": 0.9,
    "job_posting": 0.8, "customer_review": 0.85,
    "blog": 0.55, "article": 0.5, "interview": 0.6, "podcast": 0.55,
    "newsletter": 0.5,
    "pricing_page": 0.7, "product_page": 0.65, "case_study": 0.6,
    "funding_news": 0.55,
    "press_release": 0.25, "marketing": 0.2, "seo_article": 0.2,
    "company_announcement": 0.25,
}
DEFAULT_SOURCE_QUALITY = 0.4


def content_words(article: dict) -> set[str]:
    """Meaningful words in an article, stripped of stopwords/category
    keywords and lightly stemmed so that e.g. "reports"/"reporting" match."""
    text = f"{article.get('title', '')} {article.get('text', '')}".lower()
    words = set()
    for w in _WORD_RE.findall(text):
        if w in _STOPWORDS or len(w) <= 2:
            continue
        stem = _stem(w)
        if stem in _STOPWORD_STEMS or len(stem) <= 2:
            continue
        words.add(stem)
    return words


def relevance(a: dict, b: dict) -> tuple[float, set[str]]:
    """Jaccard similarity over content words -- NOT raw keyword overlap."""
    wa, wb = content_words(a), content_words(b)
    if not wa or not wb:
        return 0.0, set()
    shared = wa & wb
    union = wa | wb
    return len(shared) / len(union), shared


def classify_evidence_type(matches: dict[str, list[str]]) -> str:
    if "PURCHASE" in matches:
        return "COMMERCIALE"
    if "PAIN" in matches:
        return "DOULEUR"
    if "NEED" in matches:
        return "BESOIN"
    if "AUTOMATION" in matches:
        return "AUTOMATISATION"
    if "BUSINESS" in matches:
        return "BUSINESS"
    return "ASSOCIEE"


def _text_similarity(a: dict, b: dict) -> float:
    ta = f"{a.get('title', '')} {a.get('text', '')}"
    tb = f"{b.get('title', '')} {b.get('text', '')}"
    return SequenceMatcher(None, ta, tb).ratio()


def build_source_families(articles: list[dict]) -> dict[str, str]:
    """Group articles that are not independent of each other into families
    sharing one family id (brief section 9). Two things break independence:

    1. Near-identical text -- a press release and two posts rewording it.
    2. Same origin -- five issues from one GitHub repo, five videos from
       one YouTube channel, twenty ad variants from one advertiser. That
       is one voice repeating itself, not five corroborations. Real
       collected data made this obvious: a bot filing repetitive issues in
       a single repo was scoring as three "independent" sources.

    The family id is the id of the earliest (by date) member.
    """
    parent: dict[str, str] = {a["id"]: a["id"] for a in articles}
    by_id = {a["id"]: a for a in articles}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        rx, ry = find(x), find(y)
        if rx == ry:
            return
        if by_id[ry].get("date", "") < by_id[rx].get("date", ""):
            rx, ry = ry, rx
        parent[ry] = rx

    by_origin: dict[str, list[str]] = defaultdict(list)
    for article in articles:
        origin = article.get("origin")
        if origin:
            by_origin[origin].append(article["id"])
    for same_origin_ids in by_origin.values():
        first = same_origin_ids[0]
        for other in same_origin_ids[1:]:
            union(first, other)

    for i, a in enumerate(articles):
        for b in articles[i + 1:]:
            if _text_similarity(a, b) >= DUPLICATE_TEXT_SIMILARITY:
                union(a["id"], b["id"])

    return {a["id"]: find(a["id"]) for a in articles}


@dataclass
class Evidence:
    evidence_id: str
    candidate_article_id: str
    source_article_id: str
    source: str
    platform: str
    title: str
    url: str
    date: str
    excerpt: str
    evidence_type: str
    relevance_score: float
    shared_terms: list[str]
    source_type: str  # "direct" | "independent" | "derivative"
    family_id: str
    source_quality: float

    def to_dict(self) -> dict:
        return {
            "evidence_id": self.evidence_id,
            "candidate_article_id": self.candidate_article_id,
            "source_article_id": self.source_article_id,
            "source": self.source,
            "platform": self.platform,
            "title": self.title,
            "url": self.url,
            "date": self.date,
            "excerpt": self.excerpt[:280],
            "evidence_type": self.evidence_type,
            "relevance_score": round(self.relevance_score, 3),
            "shared_terms": self.shared_terms,
            "source_type": self.source_type,
            "family_id": self.family_id,
            "source_quality": self.source_quality,
        }


def _make_evidence(candidate_id: str, article: dict, family_id: str,
                    relevance_score: float, shared: set[str],
                    source_type: str) -> Evidence:
    matches = match_keywords(f"{article.get('title', '')} {article.get('text', '')}")
    return Evidence(
        evidence_id=f"ev_{candidate_id}_{article['id']}",
        candidate_article_id=candidate_id,
        source_article_id=article["id"],
        source=article.get("source", "unknown"),
        platform=article.get("platform", article.get("source", "unknown")),
        title=article.get("title", ""),
        url=article.get("url", ""),
        date=article.get("date", ""),
        excerpt=article.get("text", ""),
        evidence_type=classify_evidence_type(matches),
        relevance_score=relevance_score,
        shared_terms=sorted(shared),
        source_type=source_type,
        family_id=family_id,
        source_quality=SOURCE_QUALITY_WEIGHTS.get(
            article.get("platform", ""), DEFAULT_SOURCE_QUALITY
        ),
    )


def gather_evidence(candidate_article: dict, corpus: list[dict],
                     families: dict[str, str]) -> list[Evidence]:
    """Search the corpus for evidence relevant to a single candidate article."""
    evidence: list[Evidence] = []

    own_family = families.get(candidate_article["id"], candidate_article["id"])
    evidence.append(_make_evidence(
        candidate_article["id"], candidate_article, own_family,
        relevance_score=1.0, shared=content_words(candidate_article),
        source_type="direct",
    ))
    seen_families = {own_family}

    for other in corpus:
        if other["id"] == candidate_article["id"]:
            continue
        score, shared = relevance(candidate_article, other)
        if score < MIN_RELEVANCE or len(shared) < MIN_SHARED_CONTENT_WORDS:
            continue
        other_family = families.get(other["id"], other["id"])
        source_type = "derivative" if other_family in seen_families else "independent"
        evidence.append(_make_evidence(
            candidate_article["id"], other, other_family,
            relevance_score=score, shared=shared, source_type=source_type,
        ))
        seen_families.add(other_family)

    return evidence
