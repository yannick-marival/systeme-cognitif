"""Business Analysis Engine (V1, deterministic).

Turns an opportunity that has ALREADY been proven (Quality Gate) and
proven coherent (Opportunity Validation) into a structured business
dossier. It does not decide that an idea is good. It does not say
"build this". It assembles what the evidence supports so a human can
decide.

The whole module is built around one separation:

    FACT       -- literally observable in the evidence, with a source
    HYPOTHESIS -- a reasonable reading of those facts, labelled as such
    UNKNOWN    -- the evidence does not establish it, and we say so

An unknown is never promoted to a fact. No number, price, market size,
willingness to pay or competitor is ever invented: if it is not in the
evidence, the answer is "unknown". Saying "I don't know" is the point,
not a failure.

Deterministic by design (brief: use deterministic code where it
suffices). A later LLM layer may *interpret* this output, but it must
never be able to create a fact -- which is why extraction lives here,
below any generative step, and every claim carries its source.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

FACT = "FACT"
HYPOTHESIS = "HYPOTHESIS"

UNKNOWN = "unknown"

# Verdicts from Opportunity Validation that must never reach a business dossier.
NON_ANALYSABLE_VERDICTS = ("INCOHERENT", "INDETERMINABLE")

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")

# --- Vocabularies -----------------------------------------------------------
# Deliberately small and explicit. A term we cannot ground stays unknown
# rather than being guessed from surrounding words.

# How the problem is being handled TODAY. Anything here is a workaround --
# never an audience. This is what stops "we pay a reporting consultant"
# from turning the consultant into the person who suffers.
WORKAROUND_VOCAB = {
    # synonyms deliberately map to the SAME label: "excel" and "spreadsheet"
    # are one workaround, and listing them twice fragments the picture
    "excel": "Excel / tableur",
    "spreadsheet": "Excel / tableur",
    "spreadsheets": "Excel / tableur",
    "manually": "travail manuel",
    "manual": "travail manuel",
    "by hand": "travail manuel",
    "copy-paste": "copier-coller",
    "copy paste": "copier-coller",
    "consultant": "prestataire externe paye",
    "consultants": "prestataire externe paye",
    "agency": "agence externe",
    "agencies": "agence externe",
    "data entry": "saisie manuelle",
}

# Who might be SUFFERING. A term is only kept if it is not a workaround.
AUDIENCE_VOCAB = {
    "finance team": "equipe finance",
    "accounting team": "equipe comptabilite",
    "accounts payable team": "equipe comptes fournisseurs",
    "ap team": "equipe comptes fournisseurs",
    "hr team": "equipe RH",
    "sales team": "equipe commerciale",
    "support team": "equipe support",
    "small business": "PME / petite entreprise",
    "small businesses": "PME / petite entreprise",
    "smb": "PME / petite entreprise",
    "smbs": "PME / petite entreprise",
    "startup": "startup",
    "startups": "startup",
    "freelancer": "independant",
    "freelancers": "independant",
}

# Observable pain -> a value a solution COULD create. The marker is a fact;
# the value it implies is only ever a hypothesis.
VALUE_MARKERS = [
    (("hours", "hour", "days", "time-consuming", "time consuming", "forever", "waste", "spend"),
     "time_saving", "gain de temps"),
    (("error", "errors", "error-prone", "mistakes", "mistake"),
     "error_reduction", "reduction des erreurs"),
    (("expensive", "too expensive", "costly", "cheaper", "cost"),
     "cost_reduction", "reduction des couts"),
    (("manual", "manually", "repetitive", "by hand"),
     "automation", "automatisation d'une tache manuelle"),
]

# Observable economic activity around the problem. Observable only --
# none of this proves a market is profitable.
COMMERCIAL_MARKERS = [
    (("subscription", "monthly plan", "subscribed"), "abonnement"),
    (("pricing", "price", "$", "eur", "€"), "prix affiche"),
    (("pay", "pays", "paid", "paying"), "depense reelle constatee"),
    (("customer", "customers", "clients"), "clients existants"),
    (("pre-order", "pre-orders", "preorder"), "pre-commandes"),
    # "job" alone was removed: "at my last job" is a career mention, not a
    # hiring signal -- it wrongly credited a product launch as recruitment.
    (("hiring", "we need someone", "we are looking to hire"), "recrutement lie au probleme"),
]

# A recurring-payment reading needs money in the SAME sentence as the period.
# "monthly financial reports" is a frequency, not a subscription -- treating
# it as one inflated the monetisation evidence with two unrelated sources.
_PERIOD = ("/month", "a month", "per month", "/mo", "monthly")
_MONEY = ("$", "€", "eur", "usd", "price", "pricing", "subscription", "plan", "pay")

# Someone has already built something for this problem.
_SOLUTION_BUILT = re.compile(
    r"\b(?:built|build|launched|released|created|announces?|announced|switched to)\s+"
    r"(?:an?\s+|its\s+|our\s+)?([a-z][a-z\s-]{2,40}?(?:tool|platform|software|app|solution|service))\b"
)

# Conservative product-name guess: two+ capitalised words. Site conventions
# and sentence-start noise are excluded rather than reported as products.
_PRODUCT_NAME = re.compile(r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)+)\b")
_PRODUCT_NAME_STOPLIST = {
    "show hn", "ask hn", "tell hn", "hacker news", "every monday", "acme corp",
    "financial reporting analyst", "free shipping", "deep report",
}
# Words that indicate the sentence is actually about a product/solution.
_PRODUCT_CONTEXT = (
    "review", "switched to", "using", "built", "tool", "platform", "software",
    "app", "product", "subscription", "saved us", "we use", "launched",
)

def _is_recurring_payment(sentence_lower: str) -> bool:
    if "subscription" in sentence_lower or "subscribed" in sentence_lower:
        return True
    return (any(p in sentence_lower for p in _PERIOD)
            and any(m in sentence_lower for m in _MONEY))


MONETIZATION_RULES = [
    (_is_recurring_payment, "SaaS par abonnement"),
    (lambda s: any(m in s for m in ("consultant", "agency", "consulting")),
     "prestation de service"),
    (lambda s: any(m in s for m in ("marketplace", "commission", "sellers")),
     "marketplace / commission"),
    (lambda s: any(m in s for m in ("license", "licence")),
     "licence logicielle"),
]

# Questions this layer structurally cannot answer from web evidence alone.
STRUCTURAL_UNKNOWNS = [
    "taille du marche",
    "disposition a payer au-dela des cas anecdotiques",
    "cout d'acquisition client",
    "faisabilite technique reelle",
]


@dataclass
class Claim:
    """An assertion that always knows where it came from."""
    claim: str
    type: str
    source: str
    evidence: str

    def to_dict(self) -> dict:
        return {
            "claim": self.claim,
            "type": self.type,
            "source": self.source,
            "evidence": self.evidence[:240],
        }


@dataclass
class BusinessDossier:
    opportunity_id: str
    status: str  # ANALYSABLE | NON_EXPLOITABLE
    problem: dict
    audience: dict
    current_workarounds: List[dict]
    value: dict
    commercial_signals: List[dict]
    existing_solutions: List[dict]
    monetization: dict
    facts: List[Claim]
    hypotheses: List[Claim]
    unknowns: List[str]
    limitations: List[str]
    sources: List[dict]
    confidence: str
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "opportunity_id": self.opportunity_id,
            "status": self.status,
            "problem": self.problem,
            "audience": self.audience,
            "current_workarounds": self.current_workarounds,
            "value": self.value,
            "commercial_signals": self.commercial_signals,
            "existing_solutions": self.existing_solutions,
            "monetization": self.monetization,
            "facts": [c.to_dict() for c in self.facts],
            "hypotheses": [c.to_dict() for c in self.hypotheses],
            "unknowns": self.unknowns,
            "limitations": self.limitations,
            "sources": self.sources,
            "confidence": self.confidence,
            "reasons": self.reasons,
        }


def _sentences(article: dict) -> List[str]:
    blob = "{}. {}".format(article.get("title", ""), article.get("text", ""))
    return [s.strip() for s in _SENTENCE_SPLIT.split(blob) if len(s.strip()) >= 10]


def _find_terms(text_lower: str, vocab: dict) -> List[str]:
    return [term for term in vocab if term in text_lower]


def _extract_workarounds(articles: List[dict]) -> List[dict]:
    found = {}
    for article in articles:
        for sentence in _sentences(article):
            lowered = sentence.lower()
            for term in _find_terms(lowered, WORKAROUND_VOCAB):
                label = WORKAROUND_VOCAB[term]
                entry = found.setdefault(label, {
                    "workaround": label, "type": "CURRENT_WORKAROUND",
                    "sources": [], "evidence": sentence[:200],
                })
                if article["id"] not in entry["sources"]:
                    entry["sources"].append(article["id"])
    return sorted(found.values(), key=lambda w: (-len(w["sources"]), w["workaround"]))


def _extract_audience(articles: List[dict]) -> dict:
    """Audience = who suffers. A term that denotes something you pay for or
    a tool you use is a workaround, never an audience -- so anything in
    WORKAROUND_VOCAB is excluded here by construction (Cas 2)."""
    identified = {}
    for article in articles:
        for sentence in _sentences(article):
            lowered = sentence.lower()
            for term in _find_terms(lowered, AUDIENCE_VOCAB):
                if term in WORKAROUND_VOCAB:
                    continue
                label = AUDIENCE_VOCAB[term]
                entry = identified.setdefault(label, {
                    "audience": label, "role": "AFFECTED_USER",
                    "sources": [], "evidence": sentence[:200],
                })
                if article["id"] not in entry["sources"]:
                    entry["sources"].append(article["id"])

    if not identified:
        return {"identified": [], "unknown": ["audience concernee"], "confidence": UNKNOWN}

    items = sorted(identified.values(), key=lambda a: (-len(a["sources"]), a["audience"]))
    corroborated = max(len(a["sources"]) for a in items)
    return {
        "identified": items,
        "unknown": [],
        "confidence": "medium" if corroborated >= 2 else "low",
    }


def _extract_value(articles: List[dict]) -> dict:
    facts: List[Claim] = []
    hypotheses: List[Claim] = []
    seen_kinds = set()

    for article in articles:
        for sentence in _sentences(article):
            lowered = sentence.lower()
            for markers, kind, label in VALUE_MARKERS:
                if not any(m in lowered for m in markers):
                    continue
                facts.append(Claim(
                    claim="Les preuves decrivent ce type de penibilite : {}".format(label),
                    type=FACT, source=article["id"], evidence=sentence,
                ))
                if kind not in seen_kinds:
                    seen_kinds.add(kind)
                    hypotheses.append(Claim(
                        claim="Une solution pourrait apporter : {}".format(label),
                        type=HYPOTHESIS, source=article["id"], evidence=sentence,
                    ))
    return {
        "facts": [c.to_dict() for c in facts],
        "hypotheses": [c.to_dict() for c in hypotheses],
        # deliberately never a monetary figure: no amount is derivable from this evidence
        "quantified_value": UNKNOWN,
    }


def _extract_commercial_signals(articles: List[dict], evidence_items: List[dict]) -> List[dict]:
    commercial_ids = {
        e["source_article_id"] for e in evidence_items
        if e.get("evidence_type") == "COMMERCIALE"
    }
    signals = {}
    for article in articles:
        for sentence in _sentences(article):
            lowered = sentence.lower()
            for markers, label in COMMERCIAL_MARKERS:
                if not any(m in lowered for m in markers):
                    continue
                entry = signals.setdefault(label, {
                    "signal": label, "type": FACT, "sources": [], "evidence": sentence[:200],
                })
                if article["id"] not in entry["sources"]:
                    entry["sources"].append(article["id"])
                if article["id"] in commercial_ids:
                    entry["classified_commercial_by_evidence_engine"] = True
    return sorted(signals.values(), key=lambda s: (-len(s["sources"]), s["signal"]))


def _extract_existing_solutions(articles: List[dict]) -> List[dict]:
    solutions = {}
    for article in articles:
        for sentence in _sentences(article):
            for match in _SOLUTION_BUILT.finditer(sentence.lower()):
                label = match.group(1).strip()
                entry = solutions.setdefault(label, {
                    "solution": label, "type": FACT,
                    "detected_by": "explicit_build_or_switch_statement",
                    "sources": [], "evidence": sentence[:200],
                })
                if article["id"] not in entry["sources"]:
                    entry["sources"].append(article["id"])

            # A capitalised phrase is only a candidate product if the sentence
            # actually talks about a product. Without this, "Issue: Need CSV
            # export..." reported "Need CSV" as a possible competitor.
            if not any(w in sentence.lower() for w in _PRODUCT_CONTEXT):
                continue
            for match in _PRODUCT_NAME.finditer(sentence):
                name = match.group(1).strip()
                if name.lower() in _PRODUCT_NAME_STOPLIST or len(name) < 5:
                    continue
                entry = solutions.setdefault(name, {
                    "solution": name,
                    # a capitalised phrase is a guess, never a proven product
                    "type": HYPOTHESIS,
                    "detected_by": "capitalised_name_guess",
                    "sources": [], "evidence": sentence[:200],
                })
                if article["id"] not in entry["sources"]:
                    entry["sources"].append(article["id"])
    return sorted(solutions.values(), key=lambda s: (s["type"] != FACT, -len(s["sources"]), s["solution"]))


def _extract_monetization(articles: List[dict]) -> dict:
    hypotheses = {}
    for article in articles:
        for sentence in _sentences(article):
            lowered = sentence.lower()
            for matches, model in MONETIZATION_RULES:
                if not matches(lowered):
                    continue
                entry = hypotheses.setdefault(model, {
                    "model": model, "type": HYPOTHESIS,
                    "justification": sentence[:200], "sources": [],
                })
                if article["id"] not in entry["sources"]:
                    entry["sources"].append(article["id"])

    if not hypotheses:
        # Cas 3: no commercial signal -> say unknown, never invent a model
        return {"hypotheses": [], "evidence": [], "confidence": UNKNOWN}

    items = sorted(hypotheses.values(), key=lambda m: (-len(m["sources"]), m["model"]))
    return {
        "hypotheses": items,
        "evidence": [{"model": m["model"], "sources": m["sources"]} for m in items],
        "confidence": "low",  # a monetisation model is never validated at this stage
    }


def _confidence(validation_verdict: str, audience: dict, commercial_signals: List[dict],
                 source_count: int) -> str:
    if validation_verdict != "COHERENT":
        return "low"
    if source_count >= 3 and commercial_signals and audience["confidence"] != UNKNOWN:
        return "medium"  # never "high": nothing here is market-validated
    return "low"


def analyse(opportunity_id: str, validation, evidence_items: List[dict],
            article_lookup: dict) -> BusinessDossier:
    """Build a business dossier from validated, coherent evidence."""
    verdict = validation["verdict"] if isinstance(validation, dict) else validation.verdict
    validation_dict = validation if isinstance(validation, dict) else validation.to_dict()

    articles = [
        article_lookup[e["source_article_id"]]
        for e in evidence_items if e["source_article_id"] in article_lookup
    ]
    sources = [
        {"article_id": a["id"], "platform": a.get("platform", ""),
         "title": a.get("title", ""), "url": a.get("url", "")}
        for a in articles
    ]

    if verdict in NON_ANALYSABLE_VERDICTS:
        # Cas 7: a cluster that failed validation is not a business opportunity.
        return BusinessDossier(
            opportunity_id=opportunity_id, status="NON_EXPLOITABLE",
            problem={"statement": None, "source": None, "confidence": UNKNOWN},
            audience={"identified": [], "unknown": ["audience concernee"], "confidence": UNKNOWN},
            current_workarounds=[], value={"facts": [], "hypotheses": [], "quantified_value": UNKNOWN},
            commercial_signals=[], existing_solutions=[],
            monetization={"hypotheses": [], "evidence": [], "confidence": UNKNOWN},
            facts=[], hypotheses=[],
            unknowns=["tout : les preuves ne decrivent pas un probleme unique"],
            limitations=["Analyse business non conduite : l'opportunite a echoue a la validation de coherence."],
            sources=sources, confidence=UNKNOWN,
            reasons=["Verdict de validation = {} : aucune analyse business n'est menee.".format(verdict)],
        )

    problem = {
        "statement": validation_dict["problem"]["statement"],
        "source": validation_dict["problem"]["statement_source_article_id"],
        "confidence": validation_dict["problem"]["confidence"],
        # the problem is never restated here -- Validation already established it
        "origin": "opportunity_validation",
    }

    audience = _extract_audience(articles)
    workarounds = _extract_workarounds(articles)
    value = _extract_value(articles)
    commercial_signals = _extract_commercial_signals(articles, evidence_items)
    existing_solutions = _extract_existing_solutions(articles)
    monetization = _extract_monetization(articles)

    facts = [Claim(**{k: v for k, v in c.items() if k in ("claim", "type", "source", "evidence")})
             for c in value["facts"]]
    hypotheses = [Claim(**{k: v for k, v in c.items() if k in ("claim", "type", "source", "evidence")})
                  for c in value["hypotheses"]]

    unknowns = list(STRUCTURAL_UNKNOWNS)
    if audience["confidence"] == UNKNOWN:
        unknowns.insert(0, "audience concernee")
    if not existing_solutions:
        unknowns.append("concurrence existante")
    if monetization["confidence"] == UNKNOWN:
        unknowns.append("modele economique")

    limitations = [
        "La presence d'un produit ou d'une entreprise ne prouve pas qu'un marche soit rentable.",
        "Aucun montant, taille de marche ou prix n'est deduit : seules les valeurs citees dans les preuves apparaissent.",
        "Les preuves proviennent du web public et ne constituent pas une etude de marche.",
    ]

    return BusinessDossier(
        opportunity_id=opportunity_id, status="ANALYSABLE",
        problem=problem, audience=audience, current_workarounds=workarounds,
        value=value, commercial_signals=commercial_signals,
        existing_solutions=existing_solutions, monetization=monetization,
        facts=facts, hypotheses=hypotheses, unknowns=unknowns,
        limitations=limitations, sources=sources,
        confidence=_confidence(verdict, audience, commercial_signals, len(sources)),
        reasons=["Opportunite coherente : analyse business conduite sur {} source(s).".format(len(sources))],
    )


def render(dossier) -> str:
    """Factual, concise human summary. No storytelling, no pitch."""
    d = dossier.to_dict() if isinstance(dossier, BusinessDossier) else dossier
    line = "=" * 60
    out = [line, " BUSINESS ANALYSIS", line, ""]

    if d["status"] == "NON_EXPLOITABLE":
        out += ["NON EXPLOITABLE", d["reasons"][0] if d["reasons"] else "", ""]
        return "\n".join(out)

    out += ["PROBLEME", d["problem"]["statement"] or UNKNOWN,
            "(source: {})".format(d["problem"]["source"]), ""]

    out.append("QUI SOUFFRE ?")
    if d["audience"]["identified"]:
        for a in d["audience"]["identified"]:
            out.append("- {} (sources: {})".format(a["audience"], ", ".join(a["sources"])))
    else:
        out.append(UNKNOWN)
    out.append("")

    out.append("SOLUTION ACTUELLE")
    for w in d["current_workarounds"] or []:
        out.append("- {} (sources: {})".format(w["workaround"], ", ".join(w["sources"])))
    if not d["current_workarounds"]:
        out.append(UNKNOWN)
    out.append("")

    out.append("VALEUR POTENTIELLE")
    for h in d["value"]["hypotheses"]:
        out.append("- [HYPOTHESE] {} (source: {})".format(h["claim"], h["source"]))
    out.append("- valeur chiffree : {}".format(d["value"]["quantified_value"]))
    out.append("")

    out.append("SIGNAUX COMMERCIAUX")
    for s in d["commercial_signals"] or []:
        out.append("- {} (sources: {})".format(s["signal"], ", ".join(s["sources"])))
    if not d["commercial_signals"]:
        out.append(UNKNOWN)
    out.append("")

    out.append("SOLUTIONS EXISTANTES")
    for s in d["existing_solutions"] or []:
        out.append("- [{}] {} (sources: {})".format(s["type"], s["solution"], ", ".join(s["sources"])))
    if not d["existing_solutions"]:
        out.append(UNKNOWN)
    out.append("")

    out.append("MONETISATION")
    for m in d["monetization"]["hypotheses"] or []:
        out.append("- [HYPOTHESE] {} (sources: {})".format(m["model"], ", ".join(m["sources"])))
    if not d["monetization"]["hypotheses"]:
        out.append(UNKNOWN)
    out.append("")

    out += ["CE QUE NOUS NE SAVONS PAS"] + ["- " + u for u in d["unknowns"]] + [""]
    out += ["LIMITES"] + ["- " + l for l in d["limitations"]] + [""]
    out += ["CONFIANCE", d["confidence"], ""]
    out += ["SOURCES"] + ["- {} [{}] {}".format(s["article_id"], s["platform"], s["title"][:60])
                          for s in d["sources"]]
    return "\n".join(out)
