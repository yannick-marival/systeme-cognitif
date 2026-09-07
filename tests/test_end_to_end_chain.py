"""Premier test end-to-end de la chaine complete.

    RESEARCH -> EVIDENCE UPDATE -> CONSOLIDATION -> BUSINESS -> RANKING

Le pipeline de production ne lance pas de recherche (invariant teste
ailleurs : deterministe et hors reseau). Ces tests exercent donc la chaine
avec un backend injecte, ce qui est le mode d'emploi documente de
`execute()` -- et surtout, ils la font aller jusqu'au bout.

Ils existent parce que le run reel a montre que SUPPORTED n'apparaissait
jamais sur donnees reelles. Il fallait distinguer une chaine CASSEE d'une
chaine simplement AFFAMEE. Ces tests prouvent qu'elle n'est pas cassee, et
echouent si un maillon disparait.
"""
import itertools

import pytest

from agents.business_qualification import qualify
from agents.evidence_engine import MIN_RELEVANCE, content_words, relevance
from agents.evidence_update import (
    REFUTED,
    SUPPORTED,
    UNKNOWN,
    update_knowledge_state,
)
from agents.opportunity_consolidation import (
    INDEPENDENT_SUPPORT,
    NO_RESEARCH_PERFORMED,
    consolidate,
)
from agents.ranking_engine import A_EXPLOITER, REASON_SUPPORTED_STRONG, rank_opportunity
from agents.research_engine import CLAIM_SUPPORTED, build_research_plan, execute

STATEMENT = ("Users keep asking for automated financial report exports because "
             "manually compiling reports in spreadsheets is too time-consuming.")

QUESTION = {
    "id": "Q001",
    "question": "Existe-t-il des entreprises qui paient actuellement pour resoudre ce probleme ?",
    "priority": "HIGH",
    "status": "UNVERIFIED",
    "related_unknown": "prix pratiques",
    "evidence_required": ["PRICING"],
}

PLAN = {"opportunity_id": "opp_test", "status": "MORE_EVIDENCE_REQUIRED",
        "problem_statement": STATEMENT, "questions": [QUESTION]}

VENDOR_A = {
    "title": "Automated financial report exports pricing",
    "text": ("Teams compiling financial reports manually in spreadsheets waste time. "
             "Our automated report export tool costs CHF 49/month per user."),
    "url": "https://vendor-a.example/pricing", "platform": "blog", "source": "blog",
    "date": "2025-11-02",
}
VENDOR_B = {
    "title": "Financial reporting automation: exports and spreadsheets",
    "text": ("Compiling financial reports manually is time-consuming for finance users. "
             "We charge $39 per month for automated spreadsheet exports."),
    "url": "https://vendor-b.example/blog", "platform": "blog", "source": "blog",
    "date": "2025-10-14",
}
OFF_TOPIC = {
    "title": "Kubernetes ingress controller pricing tiers",
    "text": "Our managed cluster costs $99 per month for the pro plan.",
    "url": "https://k8s-vendor.example/pricing", "platform": "blog", "source": "blog",
}


def backend(sources):
    return lambda query, limit=5: list(sources)


def run_chain(sources, business_value=95.5, qualification="EXCEPTIONAL"):
    """La chaine complete, sans reseau, sans agent modifie."""
    plan = execute(build_research_plan(PLAN), backend(sources), limit=5)
    question = plan.questions[0]

    update = update_knowledge_state(question.question_id, question.findings,
                                    STATEMENT, opportunity_id="opp_test")

    opportunity = {"id": "opp_test", "problem": {"statement": STATEMENT},
                   "investigation_plan": PLAN, "scores": {"OPPORTUNITY": 96.9}}
    consolidation = consolidate(opportunity, {question.question_id: update})

    opportunity["epistemic"] = {
        "state": consolidation.epistemic_state,
        "diagnostics": consolidation.diagnostics,
        "knowledge_summary": consolidation.knowledge_summary,
    }
    qualified = qualify(opportunity, {"epistemic_state": consolidation.epistemic_state})
    opportunity["business"] = {
        "business_value": business_value, "qualification": qualification,
        "epistemic_confidence": qualified.epistemic_confidence,
        "business_dimensions": qualified.business_dimensions,
    }
    return plan, update, consolidation, rank_opportunity(opportunity)


# --- La chaine va jusqu'au bout ---------------------------------------------

def test_the_full_chain_reaches_supported_from_admissible_sources():
    """LE test de ce chapitre : preuve que la chaine n'est pas cassee.
    Echoue si n'importe quel maillon cesse de transmettre."""
    plan, update, consolidation, ranked = run_chain([VENDOR_A, VENDOR_B])

    assert plan.questions[0].outcome == CLAIM_SUPPORTED
    assert update.new_state == SUPPORTED
    assert update.independent_supporting_sources == 2
    assert consolidation.epistemic_state == SUPPORTED
    assert INDEPENDENT_SUPPORT in consolidation.diagnostics
    assert ranked.priority_band == A_EXPLOITER
    assert REASON_SUPPORTED_STRONG in ranked.ranking_reasons


def test_the_supporting_evidence_is_verbatim_from_the_sources():
    """Aucun maillon n'a le droit de reformuler : l'extrait doit se
    retrouver caractere pour caractere dans la source."""
    plan, _, _, _ = run_chain([VENDOR_A, VENDOR_B])

    excerpts = [f.excerpt for f in plan.questions[0].findings if f.excerpt]
    assert excerpts
    for excerpt in excerpts:
        assert any(excerpt in "{}. {}".format(s["title"], s["text"])
                   for s in (VENDOR_A, VENDOR_B))


def test_supported_survives_the_business_axis_without_being_averaged():
    """La valeur business ne doit ni creer ni detruire l'etat epistemique."""
    _, _, weak, weak_ranked = run_chain([VENDOR_A, VENDOR_B],
                                        business_value=5.0, qualification="LOW")
    _, _, strong, strong_ranked = run_chain([VENDOR_A, VENDOR_B],
                                            business_value=95.5, qualification="EXCEPTIONAL")

    assert weak.epistemic_state == strong.epistemic_state == SUPPORTED, \
        "la valeur business ne cree ni ne detruit l'etat epistemique"
    assert weak_ranked.priority_band != strong_ranked.priority_band, \
        "a etat epistemique egal, la valeur business decide de la bande"
    assert strong_ranked.priority_band == A_EXPLOITER


# --- Les barrieres tiennent toujours -----------------------------------------

def test_a_single_source_never_reaches_supported():
    """Une seule source est un temoignage, pas un fait consolide."""
    _, update, consolidation, ranked = run_chain([VENDOR_A])

    assert update.new_state == UNKNOWN
    assert consolidation.epistemic_state == UNKNOWN
    assert ranked.priority_band != A_EXPLOITER


def test_two_pages_of_one_publisher_never_reach_supported():
    """Meme domaine = une seule voix, meme avec deux URLs ET deux textes.

    La premiere version de ce test dupliquait VENDOR_A en ne changeant que
    l'URL : les deux extraits etant identiques, c'est la regle 'copie
    verbatim' qui les regroupait, pas la regle de domaine. Le test passait
    pour la mauvaise raison et ne detectait pas la suppression du
    regroupement par domaine. Ici les deux pages disent des choses
    differentes : seul le domaine peut encore les reunir.
    """
    other_page = {
        "title": "Automated financial report exports for spreadsheet users",
        "text": ("Users compiling reports manually lose time every month. "
                 "Our enterprise spreadsheet report export plan is priced at "
                 "CHF 199/month for financial users."),
        "url": "https://vendor-a.example/enterprise", "platform": "blog", "source": "blog",
    }
    _, update, consolidation, _ = run_chain([VENDOR_A, other_page])

    assert len(update.admitted_findings) == 2, "deux extraits distincts sont admis"
    assert {f["excerpt"] for f in update.admitted_findings}.__len__() == 2, \
        "les deux extraits doivent bien etre differents"
    assert update.independent_supporting_sources == 1, "un editeur, une seule voix"
    assert consolidation.epistemic_state == UNKNOWN


def test_off_topic_sources_never_produce_supported():
    """Le faux positif lexical historique : un prix affiche sur un sujet
    different n'est pas une preuve sur CE probleme."""
    _, update, consolidation, ranked = run_chain([OFF_TOPIC, VENDOR_B])

    assert update.new_state == UNKNOWN
    assert consolidation.epistemic_state == UNKNOWN
    assert ranked.priority_band != A_EXPLOITER


def test_finding_nothing_is_never_a_refutation():
    _, update, consolidation, _ = run_chain([])

    assert update.new_state == UNKNOWN
    assert consolidation.epistemic_state != REFUTED


# --- Limite connue, mesuree, et volontairement non corrigee ------------------

def test_relevance_saturates_on_lexically_rich_sources():
    """CARACTERISATION D'UNE LIMITE CONNUE, pas d'un comportement souhaite.

    relevance() est un Jaccard sur des ENSEMBLES de mots de contenu. Face a
    un enonce de probleme (13 mots) et a un document reel (78 a 933 mots
    distincts), le score est borne par |enonce| / |document| : au-dela
    d'environ 108 mots distincts, MIN_RELEVANCE devient inatteignable QUEL
    QUE SOIT le sujet. C'est la cause mesuree du 0/37 sur donnees reelles.

    Ce test echouera le jour ou la metrique sera corrigee. C'est voulu :
    il force a revenir ici plutot que de laisser la limite se perdre.
    """
    vocab = ["vx{}{}k".format(a, b)
             for a, b in itertools.product("abcdefghijklmnopqrstuvwxyz", repeat=2)]

    # Le titre EST l'enonce du probleme : la source ne peut pas etre plus
    # sur le sujet. Seule sa richesse lexicale varie.
    def score_with(extra_words):
        source = {"title": STATEMENT, "text": " ".join(vocab[:extra_words])}
        return relevance({"title": STATEMENT, "text": ""}, source)

    close_score, close_shared = score_with(20)
    rich_score, rich_shared = score_with(400)

    assert close_shared == rich_shared, "les deux partagent exactement les memes mots"
    assert close_score >= MIN_RELEVANCE, "source courte et sur le sujet : acceptee"
    assert rich_score < MIN_RELEVANCE, (
        "source identique sur le fond mais lexicalement riche : rejetee. "
        "Limite connue de la metrique, pas un jugement sur le sujet.")


def test_real_world_sources_are_lexically_richer_than_the_threshold_allows():
    """Le seuil est-il atteignable par une source web reelle ?

    Mesure faite sur le run reel : 17 sources, 78 a 933 mots de contenu
    distincts. On verifie ici la borne, pas le reseau.
    """
    reference_size = len(content_words({"title": STATEMENT, "text": ""}))
    max_source_size = reference_size / MIN_RELEVANCE

    assert max_source_size < 150, (
        "au-dela de {:.0f} mots distincts aucune source ne peut passer ; "
        "les documents web reels mesures en comptent 78 a 933"
        .format(max_source_size))


# --- L'angle mort trouve pendant le run reel --------------------------------

def test_never_researched_is_reported_per_claim_not_per_opportunity():
    """Angle mort mesure : apres une recherche reelle sur les questions
    HIGH, l'opportunite portait encore le diagnostic NO_RESEARCH_PERFORMED
    -- vrai pour les questions non recherchees, faux pour l'opportunite.

    Ce test fige la realite observee et la rend visible. Il documente
    pourquoi la bande affichait 'jamais_recherche' apres 7 requetes et 37
    sources examinees.
    """
    plan_with_two = dict(PLAN)
    plan_with_two["questions"] = [QUESTION, dict(QUESTION, id="Q002", priority="MEDIUM")]

    plan = execute(build_research_plan(plan_with_two), backend([VENDOR_A, VENDOR_B]))
    update = update_knowledge_state("Q001", plan.questions[0].findings,
                                    STATEMENT, opportunity_id="opp_test")

    opportunity = {"id": "opp_test", "problem": {"statement": STATEMENT},
                   "investigation_plan": plan_with_two}
    consolidation = consolidate(opportunity, {"Q001": update})

    researched = [c for c in consolidation.claims if c.question_id == "Q001"][0]
    untouched = [c for c in consolidation.claims if c.question_id == "Q002"][0]

    assert NO_RESEARCH_PERFORMED not in researched.diagnostics
    assert NO_RESEARCH_PERFORMED in untouched.diagnostics
    # et voila l'angle mort : au niveau opportunite, les deux se confondent
    assert NO_RESEARCH_PERFORMED in consolidation.diagnostics, (
        "diagnostic agrege : une seule question non recherchee suffit a faire "
        "dire 'jamais recherche' a une opportunite qui l'a bel et bien ete")
