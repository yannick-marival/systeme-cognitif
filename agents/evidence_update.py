"""Evidence Update -- controlled evolution of the knowledge state (Chapter 9).

The Research Engine says "here is what I found".
This module says "here is what those observations let us actually consider
known" -- and, most of the time, "I still don't know".

THE SEPARATION THIS MODULE EXISTS FOR:

    CLAIM_SUPPORTED      (a local research observation)
        is NOT
    KnowledgeState.SUPPORTED   (the system's consolidated belief)

    CLAIM_NOT_SUPPORTED  (we did not find it)
        is NOT
    KnowledgeState.REFUTED     (we found it to be false)

A finding never updates the knowledge state on its own. It is admitted as
evidence only after passing every condition below, and even then it takes
several INDEPENDENT admissible findings to move a state.

CONDITIONS FOR ADMISSIBLE EVIDENCE
  A. relevance  -- the excerpt must be relevant to the CLAIM, judged with
     evidence_engine.relevance(), the same hardened function that fixed the
     Chapter 8 false positive (a Kubernetes issue accepted as pricing
     evidence because it contained the word "pricing"). No second, weaker
     notion of relevance is introduced here.
  B. informativeness -- "FinReport pricing." is verbatim and useless. An
     excerpt must carry real content words, not just the matched marker.
  C. identifiable source -- no URL, no evidence.
  D. independence -- counted by independent_families() below (domain +
     verbatim copy), so three copies of one page stay one family. NOT
     build_source_families(): that one also merges near-identical TEXT,
     which is right for whole articles and destructive for one-sentence
     excerpts.
  E. coherence -- a conflict is never silently resolved.

CONSERVATISM IS THE DEFAULT. UNKNOWN is a normal, frequent, valid outcome.
Absence of evidence is never refutation.

NO LLM, no embeddings, no ML, no new network access, no modification of
any earlier module.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

from agents.evidence_engine import (
    DEFAULT_SOURCE_QUALITY,
    MIN_RELEVANCE,
    MIN_SHARED_CONTENT_WORDS,
    SOURCE_QUALITY_WEIGHTS,
    content_words,
    relevance,
)
from agents.research_engine import CLAIM_SUPPORTED

# --- Knowledge states --------------------------------------------------------

UNKNOWN = "UNKNOWN"
SUPPORTED = "SUPPORTED"
REFUTED = "REFUTED"

VALID_STATES = (UNKNOWN, SUPPORTED, REFUTED)

# --- Decisions ---------------------------------------------------------------

UPDATE = "UPDATE"
NO_UPDATE = "NO_UPDATE"

# --- Reasons (first-class, always attached to a decision) --------------------

NO_EVIDENCE = "no_evidence"
NO_ADMISSIBLE_EVIDENCE = "no_admissible_evidence"
INSUFFICIENT_INDEPENDENCE = "insufficient_independence"
CONFLICTING_EVIDENCE = "conflicting_evidence"
SUPPORTED_BY_INDEPENDENT_SOURCES = "supported_by_independent_sources"
REFUTED_BY_INDEPENDENT_SOURCES = "refuted_by_independent_sources"

# Why a single finding was rejected -- kept so a human can audit the filter.
REJECT_NOT_SUPPORTING = "finding_does_not_support_or_refute"
REJECT_NO_EXCERPT = "no_excerpt"
REJECT_NOT_RELEVANT = "excerpt_not_relevant_to_claim"
REJECT_NOT_INFORMATIVE = "excerpt_not_informative"
REJECT_NO_SOURCE = "source_not_identifiable"
REJECT_DUPLICATE_URL = "duplicate_of_an_already_counted_url"

# --- Confidence --------------------------------------------------------------

LOW = "LOW"
MEDIUM = "MEDIUM"
HIGH = "HIGH"

# --- Thresholds --------------------------------------------------------------

# Two independent families minimum: one source is a testimony, not a
# consolidated fact. Same spirit as the Quality Gate's own minimum.
MIN_INDEPENDENT_FAMILIES = 2
# Below this many content words an excerpt carries no information beyond the
# marker that matched it ("FinReport pricing." -> 1 content word).
MIN_EXCERPT_CONTENT_WORDS = 3

SUPPORTS = "supports"
REFUTES = "refutes"

ROOT = Path(__file__).parent.parent
KNOWLEDGE_STATE_FILE = ROOT / "memory" / "knowledge_state.json"


@dataclass
class RejectedFinding:
    url: str
    title: str
    reason: str

    def to_dict(self) -> dict:
        return {"url": self.url, "title": self.title, "reason": self.reason}


@dataclass
class EvidenceUpdate:
    question_id: str
    previous_state: str
    new_state: str
    decision: str
    reason: str
    confidence: str
    findings_considered: int
    admitted_findings: List[dict] = field(default_factory=list)
    rejected_findings: List[RejectedFinding] = field(default_factory=list)
    independent_supporting_sources: int = 0
    independent_refuting_sources: int = 0
    updated_at: str = ""
    notes: List[str] = field(default_factory=list)
    # Question ids restart at Q001 for every opportunity's investigation
    # plan, so question_id alone is NOT a unique key. Without this, one
    # opportunity's knowledge silently overwrote another's and their
    # histories merged -- the system would then state a knowledge level
    # about the wrong subject. Demonstrated during the Chapter 9.5 audit.
    opportunity_id: Optional[str] = None

    @property
    def state_key(self) -> str:
        return "{}:{}".format(self.opportunity_id, self.question_id) if self.opportunity_id \
            else self.question_id

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "opportunity_id": self.opportunity_id,
            "state_key": self.state_key,
            "previous_state": self.previous_state,
            "new_state": self.new_state,
            "decision": self.decision,
            "reason": self.reason,
            "confidence": self.confidence,
            "findings_considered": self.findings_considered,
            "admitted_findings": self.admitted_findings,
            "rejected_findings": [r.to_dict() for r in self.rejected_findings],
            "independent_supporting_sources": self.independent_supporting_sources,
            "independent_refuting_sources": self.independent_refuting_sources,
            "updated_at": self.updated_at,
            "notes": self.notes,
        }


def _as_dict(finding) -> dict:
    return finding.to_dict() if hasattr(finding, "to_dict") else dict(finding)


def _stance(finding: dict) -> str:
    """Does this finding support or refute the claim?

    The Research Engine only ever produces supporting observations today,
    so `stance` is honoured when a caller supplies it -- that is the hook a
    future refutation-aware source plugs into, without this module having
    to invent refutations that nothing produced.
    """
    declared = (finding.get("stance") or "").lower()
    if declared in (SUPPORTS, REFUTES):
        return declared
    return SUPPORTS if finding.get("status") == CLAIM_SUPPORTED else ""


def _domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def _excerpt_is_informative(excerpt: str) -> bool:
    """An excerpt must say something beyond the marker that matched it."""
    return len(content_words({"title": excerpt, "text": ""})) >= MIN_EXCERPT_CONTENT_WORDS


def _is_relevant_to_claim(excerpt: str, claim_text: str) -> bool:
    if not claim_text:
        return False
    score, shared = relevance({"title": claim_text, "text": ""},
                              {"title": excerpt, "text": ""})
    return score >= MIN_RELEVANCE and len(shared) >= MIN_SHARED_CONTENT_WORDS


def _admit(findings: List[dict], claim_text: str):
    """Apply conditions A-C and URL de-duplication.

    Returns (admitted, rejected). Every rejection carries its reason so the
    filter is auditable rather than a black box.
    """
    admitted: List[dict] = []
    rejected: List[RejectedFinding] = []
    seen_urls = set()

    for finding in findings:
        url = finding.get("url") or ""
        title = finding.get("title") or ""
        stance = _stance(finding)

        if not stance:
            rejected.append(RejectedFinding(url, title, REJECT_NOT_SUPPORTING))
            continue

        excerpt = finding.get("excerpt")
        if not excerpt:
            rejected.append(RejectedFinding(url, title, REJECT_NO_EXCERPT))
            continue
        if not url:
            rejected.append(RejectedFinding(url, title, REJECT_NO_SOURCE))
            continue
        if not _is_relevant_to_claim(excerpt, claim_text):
            rejected.append(RejectedFinding(url, title, REJECT_NOT_RELEVANT))
            continue
        if not _excerpt_is_informative(excerpt):
            rejected.append(RejectedFinding(url, title, REJECT_NOT_INFORMATIVE))
            continue
        if url in seen_urls:
            # one page producing several excerpts is still one source
            rejected.append(RejectedFinding(url, title, REJECT_DUPLICATE_URL))
            continue

        seen_urls.add(url)
        entry = dict(finding)
        entry["stance"] = stance
        admitted.append(entry)

    return admitted, rejected


def independent_families(admitted: List[dict]) -> Dict[str, str]:
    """Group findings that are not independent of each other.

    Same PRINCIPLE as evidence_engine.build_source_families() -- one origin
    is one voice, and a copy is not a corroboration -- applied at the right
    granularity. That function was tried here first and had to be dropped:
    it also collapses near-identical TEXT, which is correct for whole
    articles (rewritten press releases) but destructive for one-sentence
    excerpts. Two independent people describing the same practice naturally
    write similar sentences, so the clearer the corroboration, the more
    certainly it was being merged into a single family -- genuine
    corroboration became structurally impossible.

    Here: different domain = independent publisher; identical excerpt text
    = copy-paste, one family whatever the domain.
    """
    families: Dict[str, str] = {}
    by_domain: Dict[str, str] = {}
    by_exact_text: Dict[str, str] = {}

    for finding in admitted:
        url = finding["url"]
        domain = _domain(url) or url
        text_key = " ".join((finding.get("excerpt") or "").lower().split())

        if text_key and text_key in by_exact_text:
            families[url] = by_exact_text[text_key]  # verbatim copy across sites
            continue
        if domain in by_domain:
            families[url] = by_domain[domain]
            continue

        family_id = "family:{}".format(domain)
        families[url] = family_id
        by_domain[domain] = family_id
        if text_key:
            by_exact_text[text_key] = family_id

    return families


def _confidence(supporting: int, refuting: int, admitted: List[dict]) -> str:
    if refuting and supporting:
        return LOW  # a conflict is never confident
    families = max(supporting, refuting)
    if families < MIN_INDEPENDENT_FAMILIES:
        return LOW
    qualities = [
        SOURCE_QUALITY_WEIGHTS.get(f.get("source_type", ""), DEFAULT_SOURCE_QUALITY)
        for f in admitted
    ]
    average = sum(qualities) / len(qualities) if qualities else 0.0
    if families >= 3 and average >= 0.7:
        return HIGH
    return MEDIUM


def update_knowledge_state(question_id: str, findings, claim_text: str,
                            previous_state: str = UNKNOWN,
                            opportunity_id: Optional[str] = None) -> EvidenceUpdate:
    """Decide whether new observations justify changing what we believe.

    Conservative by construction: anything short of several independent,
    relevant, informative, non-duplicate sources leaves the state untouched.

    `claim_text` must be TOPICAL text in the same language as the sources
    -- typically the problem statement, which the chain extracts verbatim
    from real articles. It must NOT be a module's display label: the
    Research Engine's French claim labels ("une source affiche un prix...")
    share no content word with English web sources, so passing one rejects
    every finding for "not relevant" and the module reports an epistemic
    conclusion when the real cause is a language mismatch. That failure
    mode is detected below rather than hidden.
    """
    if previous_state not in VALID_STATES:
        raise ValueError("unknown knowledge state: {}".format(previous_state))

    items = [_as_dict(f) for f in (findings or [])]
    now = datetime.now(timezone.utc).isoformat()

    if not items:
        return EvidenceUpdate(
            question_id=question_id, opportunity_id=opportunity_id, previous_state=previous_state,
            new_state=previous_state, decision=NO_UPDATE, reason=NO_EVIDENCE,
            confidence=LOW, findings_considered=0, updated_at=now,
            notes=["Aucune observation. L'absence de preuve n'est pas une refutation."],
        )

    admitted, rejected = _admit(items, claim_text)

    if not admitted:
        notes = ["Des sources ont ete examinees, aucune n'est admissible comme preuve. "
                 "L'etat reste inchange : ne rien trouver ne prouve pas le contraire."]
        # Distinguish "nothing relevant exists" from "the reference text
        # cannot match anything". Reporting a mechanical failure as an
        # epistemic conclusion would be its own kind of lie.
        candidates = [f for f in items if f.get("excerpt") and _stance(f)]
        if candidates and all(r.reason == REJECT_NOT_RELEVANT for r in rejected if r.reason != REJECT_NOT_SUPPORTING):
            notes.append(
                "DIAGNOSTIC : toutes les findings exploitables ont ete rejetees pour "
                "non-pertinence. Verifier que le texte de reference est bien le sujet "
                "(enonce du probleme), dans la langue des sources, et non un libelle "
                "descriptif d'un module."
            )
        return EvidenceUpdate(
            question_id=question_id, opportunity_id=opportunity_id, previous_state=previous_state,
            new_state=previous_state, decision=NO_UPDATE,
            reason=NO_ADMISSIBLE_EVIDENCE, confidence=LOW,
            findings_considered=len(items), rejected_findings=rejected,
            updated_at=now, notes=notes,
        )

    families = independent_families(admitted)
    supporting_families = {families[f["url"]] for f in admitted if f["stance"] == SUPPORTS}
    refuting_families = {families[f["url"]] for f in admitted if f["stance"] == REFUTES}
    n_support, n_refute = len(supporting_families), len(refuting_families)

    confidence = _confidence(n_support, n_refute, admitted)
    base = dict(
        question_id=question_id, opportunity_id=opportunity_id, previous_state=previous_state,
        findings_considered=len(items),
        # Full provenance is kept, not just enough to display: a source
        # reduced to url+excerpt cannot be audited downstream, and
        # Chapter 10 was measured losing source_type because of it.
        admitted_findings=[{"url": f["url"], "title": f.get("title", ""),
                            "stance": f["stance"], "excerpt": f.get("excerpt", "")[:200],
                            "source_type": f.get("source_type") or f.get("platform") or "",
                            "publication_date": f.get("publication_date") or f.get("date"),
                            "retrieved_at": f.get("retrieved_at")}
                           for f in admitted],
        rejected_findings=rejected,
        independent_supporting_sources=n_support,
        independent_refuting_sources=n_refute,
        updated_at=now, confidence=confidence,
    )

    # E -- conflict is first-class and never silently resolved
    if n_support and n_refute:
        return EvidenceUpdate(
            new_state=UNKNOWN, decision=UPDATE if previous_state != UNKNOWN else NO_UPDATE,
            reason=CONFLICTING_EVIDENCE,
            notes=["Preuves contradictoires : {} source(s) soutiennent, {} refutent. "
                   "Le conflit n'est pas tranche, l'etat redevient/reste INCONNU."
                   .format(n_support, n_refute)],
            **base
        )

    if n_support >= MIN_INDEPENDENT_FAMILIES:
        return EvidenceUpdate(
            new_state=SUPPORTED, decision=UPDATE if previous_state != SUPPORTED else NO_UPDATE,
            reason=SUPPORTED_BY_INDEPENDENT_SOURCES,
            notes=["{} sources independantes, pertinentes et informatives soutiennent le claim."
                   .format(n_support)],
            **base
        )

    if n_refute >= MIN_INDEPENDENT_FAMILIES:
        return EvidenceUpdate(
            new_state=REFUTED, decision=UPDATE if previous_state != REFUTED else NO_UPDATE,
            reason=REFUTED_BY_INDEPENDENT_SOURCES,
            notes=["{} sources independantes refutent le claim.".format(n_refute)],
            **base
        )

    return EvidenceUpdate(
        new_state=previous_state, decision=NO_UPDATE, reason=INSUFFICIENT_INDEPENDENCE,
        notes=["Preuve(s) admissible(s) mais {} source(s) independante(s) seulement "
               "(minimum {}). Une source unique reste un temoignage, pas un fait consolide."
               .format(max(n_support, n_refute), MIN_INDEPENDENT_FAMILIES)],
        **base
    )


# --- Persistence -------------------------------------------------------------
# History is appended, never overwritten: the point is to be able to answer
# "why did this become SUPPORTED, and when?" long after the fact.

def load_knowledge_state(path: Optional[Path] = None) -> dict:
    path = path or KNOWLEDGE_STATE_FILE
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_knowledge_state(state: dict, path: Optional[Path] = None) -> None:
    path = path or KNOWLEDGE_STATE_FILE
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def apply_update(state: dict, update: EvidenceUpdate) -> dict:
    """Fold one update into the knowledge state, keeping the full history.

    Keyed by `state_key` (opportunity + question), never by question_id
    alone: see the note on EvidenceUpdate.opportunity_id.
    """
    entry = state.setdefault(update.state_key, {
        "opportunity_id": update.opportunity_id,
        "question_id": update.question_id,
        "state": update.previous_state, "confidence": LOW, "history": [],
    })
    entry["state"] = update.new_state
    entry["confidence"] = update.confidence
    entry["updated_at"] = update.updated_at
    entry["history"].append(update.to_dict())
    return state


def render(update) -> str:
    u = update.to_dict() if isinstance(update, EvidenceUpdate) else update
    lines = [
        "QUESTION: {}".format(u["question_id"]),
        "",
        "PREVIOUS STATE: {}".format(u["previous_state"]),
        "NEW STATE: {}".format(u["new_state"]),
        "",
        "DECISION: {}".format(u["decision"]),
        "",
        "REASON:",
        u["reason"],
    ]
    for note in u["notes"]:
        lines.append("  {}".format(note))
    lines += [
        "",
        "EVIDENCE CONSIDERED:",
        "  {} finding(s) examinee(s)".format(u["findings_considered"]),
        "  {} source(s) independante(s) soutenant".format(u["independent_supporting_sources"]),
        "  {} source(s) independante(s) refutant".format(u["independent_refuting_sources"]),
    ]
    if u["rejected_findings"]:
        lines.append("  rejets :")
        for rejected in u["rejected_findings"][:5]:
            lines.append("    - {} ({})".format(rejected["title"][:50] or rejected["url"][:50],
                                                 rejected["reason"]))
    lines += ["", "CONFIDENCE: {}".format(u["confidence"])]
    return "\n".join(lines)
