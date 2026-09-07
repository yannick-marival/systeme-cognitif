import json
from pathlib import Path

import pytest

from agents.business_analysis import analyse
from agents.evidence_engine import classify_evidence_type
from agents.experiment_validation import plan as build_investigation_plan
from agents.opportunity_engine import match_keywords
from agents.opportunity_validation import validate
from agents.research_engine import (
    CLAIM_NOT_SUPPORTED,
    CLAIM_SUPPORTED,
    EXECUTED,
    NO_SOURCE_FOUND,
    NOT_EXECUTED,
    SOURCE_FOUND,
    SOURCE_RELEVANT,
    HallucinatedEvidence,
    ResearchPlan,
    assert_verbatim,
    build_research_plan,
    build_strategies,
    execute,
    render,
)

ROOT = Path(__file__).parent.parent
COHERENT = ["a01", "a02", "a03", "a04", "a05", "a06", "a15", "a16"]
INCOHERENT = ["a07", "a08", "a09", "a10", "a11"]


def load_articles():
    return {a["id"]: a for a in json.loads((ROOT / "memory" / "articles.json").read_text(encoding="utf-8"))}


def build_evidence(article_ids, lookup):
    items = []
    for aid in article_ids:
        article = lookup[aid]
        blob = "{} {}".format(article["title"], article["text"])
        items.append({
            "source_article_id": aid, "platform": article["platform"],
            "evidence_type": classify_evidence_type(match_keywords(blob)),
            "family_id": aid, "date": article["date"], "source_quality": 0.8,
            "source_type": "direct", "relevance_score": 1.0,
        })
    return items


def investigation_for(article_ids):
    lookup = load_articles()
    evidence = build_evidence(article_ids, lookup)
    validation = validate("c", evidence, lookup)
    dossier = analyse("opp_test", validation, evidence, lookup)
    return build_investigation_plan(dossier, validation)


def fake_backend(sources):
    """A backend that always returns the given sources -- no network."""
    def search(query, limit=5):
        return sources[:limit]
    return search


# A realistic on-topic pricing page. The earlier fixture ("FinReport
# pricing / our software costs CHF 49/month") shared almost no content word
# with the problem statement, and only passed while relevance was not
# enforced -- a fixture that a strict relevance test correctly rejects.
PRICED_SOURCE = {
    "source": "blog", "platform": "blog", "url": "https://example.com/pricing",
    "title": "Automated financial report exports pricing", "date": "2026-08-01",
    "text": ("Stop compiling financial reports manually in spreadsheets. "
             "Our software costs CHF 49/month for small teams. Cancel anytime."),
}
IRRELEVANT_SOURCE = {
    "source": "blog", "platform": "blog", "url": "https://example.com/cats",
    "title": "Ten facts about cats", "date": "2026-08-01",
    "text": "Cats sleep a lot and enjoy sunlight.",
}


# --- Plan construction -------------------------------------------------------

def test_high_priority_questions_become_search_strategies():
    investigation = investigation_for(COHERENT)
    plan = build_research_plan(investigation)

    assert plan.questions, "les questions HIGH doivent produire des strategies"
    for question in plan.questions:
        assert question.priority == "HIGH"
        assert question.strategies
        for strategy in question.strategies:
            assert strategy.query.strip()
            assert strategy.question_id == question.question_id


def test_query_uses_real_words_from_the_problem_not_stems():
    investigation = investigation_for(COHERENT)
    plan = build_research_plan(investigation)
    queries = " ".join(s.query for q in plan.questions for s in q.strategies)

    assert "financial" in queries or "report" in queries
    assert "automat " not in queries, "les radicaux ne sont pas des mots de recherche"


def test_each_strategy_declares_the_markers_that_would_support_it():
    question = {"id": "Q001", "evidence_required": ["PRICING"]}
    strategies = build_strategies(question, "automated financial report exports")

    assert strategies[0].markers, "une strategie doit dire ce qui la soutiendrait"
    assert strategies[0].expected_claim


# --- Anti-hallucination ------------------------------------------------------

def test_assert_verbatim_rejects_an_excerpt_absent_from_its_source():
    with pytest.raises(HallucinatedEvidence):
        assert_verbatim("customers are very satisfied", "Our software costs CHF 49/month.")


def test_every_supported_claim_carries_a_verbatim_excerpt():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    supported = [f for f in plan.all_findings() if f.status == CLAIM_SUPPORTED]
    assert supported
    source_text = "{}. {}".format(PRICED_SOURCE["title"], PRICED_SOURCE["text"])
    for finding in supported:
        assert finding.excerpt in source_text
        assert finding.matched_markers


def test_a_price_page_never_produces_claims_about_customers_or_market():
    """La regle du brief : "notre logiciel coute CHF 49/mois" autorise a dire
    qu'un prix est affiche, jamais que les clients sont nombreux, satisfaits,
    ni que le marche vaut X."""
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    claims = " ".join(f.claim or "" for f in plan.all_findings()).lower()
    for forbidden in ("nombreux", "satisfait", "marche vaut", "millions", "rentable"):
        assert forbidden not in claims


def test_no_finding_invents_a_source_url_or_date():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    for finding in plan.all_findings():
        assert finding.url == PRICED_SOURCE["url"]
        assert finding.publication_date == PRICED_SOURCE["date"]
        assert finding.retrieved_at, "la date de recuperation doit etre enregistree"


# --- Absence de preuve != preuve d'absence -----------------------------------

def test_finding_nothing_is_not_supported_never_refuted():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    for question in plan.questions:
        assert question.outcome == NO_SOURCE_FOUND
        assert any("absence" in n.lower() for n in question.notes)
        assert question.outcome != "REFUTED"


def test_irrelevant_sources_do_not_support_the_claim():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([IRRELEVANT_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    for finding in plan.all_findings():
        assert finding.status in (SOURCE_FOUND, SOURCE_RELEVANT, CLAIM_NOT_SUPPORTED)
        assert finding.claim is None


def test_unsupported_outcome_states_the_unknown_stays_unknown():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([IRRELEVANT_SOURCE]),
                   problem_statement=None)

    for question in plan.questions:
        joined = " ".join(question.notes).lower()
        if question.outcome == CLAIM_NOT_SUPPORTED:
            assert "reste inconnue" in joined or "absence" in joined


# --- Aucune recherche simulee ------------------------------------------------

def test_without_a_backend_nothing_is_searched_and_it_is_stated():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), search_fn=None)

    assert plan.status == NOT_EXECUTED
    assert plan.all_findings() == []
    assert any("rien n'a ete recherche" in n.lower() for n in plan.notes)


def test_a_failing_backend_never_fabricates_results():
    def broken(query, limit=5):
        raise RuntimeError("network down")

    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), broken)

    assert plan.all_findings() == []
    for question in plan.questions:
        assert any("echouee" in n.lower() for n in question.notes)


# --- Blocages ----------------------------------------------------------------

def test_a_blocked_investigation_produces_no_research():
    investigation = investigation_for(INCOHERENT)
    plan = build_research_plan(investigation)

    assert plan.status == "BLOCKED"
    assert plan.questions == []
    assert execute(plan, fake_backend([PRICED_SOURCE])).all_findings() == []


# --- Tracabilite et serialisation --------------------------------------------

def test_every_finding_is_traceable_to_its_question_and_query():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    question_ids = {q.question_id for q in plan.questions}
    for finding in plan.all_findings():
        assert finding.question_id in question_ids
        assert finding.query
        assert finding.source_type


def test_plan_is_json_serializable():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    reloaded = json.loads(json.dumps(plan.to_dict(), ensure_ascii=False))
    assert reloaded["status"] == EXECUTED
    finding = reloaded["questions"][0]["findings"][0]
    assert set(finding) >= {
        "question_id", "query", "source", "url", "title", "publication_date",
        "retrieved_at", "source_type", "excerpt", "claim", "confidence", "status",
    }


def test_confidence_from_a_single_source_stays_moderate():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    for finding in plan.all_findings():
        assert finding.confidence <= 0.75, "une source unique ne donne jamais une confiance elevee"


def test_audit_p0_a_language_mismatch_is_diagnosed_not_reported_as_no_evidence():
    """P0 demontre pendant l'audit 9.5 : le chapitre 9 diagnostiquait
    l'incompatibilite de langue, le chapitre 8 non. Il rapportait
    NO_SOURCE_FOUND / CLAIM_NOT_SUPPORTED, c'est-a-dire une conclusion
    epistemique pour une panne de comparaison."""
    from agents.research_engine import UNASSESSABLE_NO_COMMON_VOCABULARY

    english_source = {
        "source": "blog", "platform": "blog", "url": "https://example.com/a",
        "title": "Manual financial reporting", "date": "2026-08-01",
        "text": "Teams compile financial reports manually in spreadsheets every month.",
    }
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([english_source]),
                   problem_statement="les equipes compilent manuellement leurs rapports financiers")

    assert any(q.outcome == UNASSESSABLE_NO_COMMON_VOCABULARY for q in plan.questions)
    for question in plan.questions:
        if question.outcome == UNASSESSABLE_NO_COMMON_VOCABULARY:
            assert any("DIAGNOSTIC" in n for n in question.notes)
            assert question.outcome != NO_SOURCE_FOUND


def test_a_genuine_absence_is_still_reported_as_absence_not_as_a_mismatch():
    """Le diagnostic doit rester strict : une vraie recherche infructueuse
    sur des sources du bon sujet reste CLAIM_NOT_SUPPORTED."""
    on_topic_but_unhelpful = {
        "source": "blog", "platform": "blog", "url": "https://example.com/b",
        "title": "Automated financial report exports", "date": "2026-08-01",
        "text": "We discuss automated financial report exports without any figure or price.",
    }
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([on_topic_but_unhelpful]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    from agents.research_engine import UNASSESSABLE_NO_COMMON_VOCABULARY
    assert all(q.outcome != UNASSESSABLE_NO_COMMON_VOCABULARY for q in plan.questions)


def test_regression_an_off_topic_source_never_supports_a_claim():
    """LE defaut le plus grave, trouve sur une vraie recherche reseau :
    une issue GitHub sur Kubernetes ("...pricing the tiers directly from the
    Kubernetes manifests") etait enregistree comme preuve qu'un prix existe
    pour ce probleme, parce qu'elle contenait le mot "pricing".
    Une source doit d'abord porter sur CE probleme."""
    off_topic = {
        "source": "github", "platform": "github", "url": "https://github.com/x/y/issues/1",
        "title": "Kubernetes manifests", "date": "2026-09-01",
        "text": "Selling receipts, not dashboards, and pricing the tiers directly from the Kubernetes manifests.",
    }
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([off_topic]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    for finding in plan.all_findings():
        assert finding.status != CLAIM_SUPPORTED
        assert finding.claim is None
    for question in plan.questions:
        assert question.outcome != CLAIM_SUPPORTED


def test_regression_query_terms_drop_phrasing_artefacts():
    """Regression : le probleme "Users keep asking for automated financial
    report exports" produisait la requete "users keep asking automated
    financial" -- la grammaire de la phrase, pas son sujet."""
    from agents.research_engine import _query_terms

    terms = _query_terms("Users keep asking for automated financial report exports "
                         "because manually compiling reports is too time-consuming")
    for artefact in ("users", "keep", "asking", "because"):
        assert artefact not in terms
    assert "financial" in terms


def test_regression_invisible_characters_are_stripped_from_excerpts():
    """Les sources web reelles renvoient des caracteres invisibles
    (zero-width space) qui polluent les extraits stockes."""
    noisy = {
        "source": "github", "platform": "github", "url": "https://example.com/z",
        "title": "financial report tool", "date": "2026-09-01",
        "text": "This financial report tool costs $49/month​ for teams.",
    }
    plan_obj = execute(build_research_plan(investigation_for(COHERENT)),
                       fake_backend([noisy]), problem_statement="automated financial report exports manually compiling spreadsheets")

    for finding in plan_obj.all_findings():
        if finding.excerpt:
            assert "​" not in finding.excerpt


def test_regression_the_richest_sentence_is_extracted_not_the_first_match():
    """Regression : le titre "FinReport pricing." (un marqueur faible) etait
    retenu a la place de "Our software costs CHF 49/month" (deux marqueurs).
    Verbatim mais vide d'information reste un mauvais extrait."""
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    supported = [f for f in plan.all_findings() if f.status == CLAIM_SUPPORTED]
    assert supported
    assert any("CHF 49/month" in (f.excerpt or "") for f in supported)


def test_regression_executed_plan_does_not_claim_nothing_was_searched():
    """Regression : la sortie affichait STATUS EXECUTED et, deux lignes plus
    bas, "Aucune recherche n'a encore ete executee"."""
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    assert plan.status == EXECUTED
    assert not any("n'a encore ete executee" in n for n in plan.notes)
    assert "n'a encore ete executee" not in render(plan)


def test_render_shows_the_literal_excerpt_behind_each_claim():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")
    text = render(plan)

    assert "extrait litteral" in text
    assert "CHF 49/month" in text


# --- Bout en bout ------------------------------------------------------------

def test_end_to_end_chain_reaches_research_without_inventing_anything():
    investigation = investigation_for(COHERENT)
    plan = execute(build_research_plan(investigation), fake_backend([PRICED_SOURCE, IRRELEVANT_SOURCE]),
                   problem_statement="automated financial report exports manually compiling spreadsheets")

    assert plan.status == EXECUTED
    source_texts = {
        "{}. {}".format(s["title"], s["text"]) for s in (PRICED_SOURCE, IRRELEVANT_SOURCE)
    }
    for finding in plan.all_findings():
        if finding.excerpt:
            assert any(finding.excerpt in text for text in source_texts)


# --- Option D : couverture du probleme sur la meilleure phrase --------------
#
# _relevant() n'utilise plus evidence_engine.relevance(). Il mesure quelle
# PART de l'enonce du probleme une seule phrase de la source couvre. Ces
# tests verrouillent les deux defauts que ce changement corrige et la
# garde qui empeche la correction de devenir permissive.

# Ce que le pipeline produit reellement : une phrase extraite verbatim d'un
# article, 13 mots de contenu. C'est le corpus sur lequel le seuil 0.30 a
# ete calibre par l'audit.
REAL_STATEMENT = ("Users keep asking for automated financial report exports because "
                  "manually compiling reports in spreadsheets is too time-consuming.")

# Forme courte deja utilisee par les tests de ce fichier : 6 mots de contenu.
STATEMENT = "automated financial report exports manually compiling spreadsheets"

# 400 mots distincts, sans rapport, purement alphabetiques : _WORD_RE ignore
# les chiffres, donc un rembourrage numerote se reduirait a un seul radical.
NOISE = " ".join("vx{}{}k".format(a, b)
                 for a in "abcdefghijklmnopqrst" for b in "abcdefghijklmnopqrst")


def test_high1_a_long_relevant_document_is_no_longer_rejected():
    """DEFAUT HIGH-1. Avec le Jaccard, le score etait borne par
    |enonce| / |document| : au-dela d'environ 108 mots distincts aucune
    source ne pouvait passer, quel que soit son sujet. Mesure reelle :
    0 source pertinente sur 37."""
    from agents.research_engine import _relevant

    short_and_relevant = {
        "title": "Automated financial report exports",
        "text": "Compiling financial reports manually in spreadsheets is slow."}
    long_and_relevant = dict(short_and_relevant,
                             text=short_and_relevant["text"] + " " + NOISE)

    assert _relevant(short_and_relevant, STATEMENT)
    assert _relevant(long_and_relevant, STATEMENT), (
        "meme phrase pertinente, document simplement plus long : la decision "
        "ne doit plus s'inverser")


def test_high1_the_decision_no_longer_depends_on_document_length():
    """La propriete qui manquait : allonger un document sans toucher a la
    phrase pertinente ne change rien."""
    from agents.research_engine import _relevant

    relevant_sentence = {
        "title": "Product update",
        "text": "Users export financial reports manually, compiling spreadsheets by hand."}

    for extra in (0, 100, 400):
        padded = dict(relevant_sentence,
                      text=relevant_sentence["text"] + " " + " ".join(NOISE.split()[:extra]))
        assert _relevant(padded, STATEMENT), "longueur {} mots de bruit".format(extra)


MISLEADING = {"title": "Financial reports matter",
              "text": "Financial reports are important for firms."}


def test_high2_a_short_misleading_source_is_not_accepted_for_being_short():
    """DEFAUT HIGH-2. Le Jaccard recompensait la brievete : cette source
    hors sujet passait a 0.1250 parce que son union avec l'enonce etait
    petite. Contre l'enonce reel, elle ne passe plus (0.1538 < 0.30)."""
    from agents.research_engine import _relevant

    assert not _relevant(MISLEADING, REAL_STATEMENT)


def test_the_threshold_loses_its_bite_on_a_very_short_statement():
    """LIMITE MESUREE DU CORRECTIF, figee volontairement.

    La couverture divise par la taille de l'ENONCE. Le seuil de 0.30
    exige donc 0.30 * |enonce| mots partages : 4 mots sur un enonce reel
    de 13, mais seulement 1.8 sur un enonce de 6 -- en dessous de la garde
    MIN_SHARED_CONTENT_WORDS = 2, qui decide alors seule. Sur une reference
    courte, le seuil ne mord plus et la meme source trompeuse repasse.

    C'est le defaut symetrique de celui corrige : le Jaccard etait sensible
    a la longueur du DOCUMENT, la couverture l'est a celle de l'ENONCE.
    Le pipeline produit des enonces longs (13 mots ici), donc le chemin
    reel n'est pas concerne -- mais une future source dont l'enonce serait
    plus court le serait.

    Hors perimetre de cette phase : le corriger demanderait un seuil
    supplementaire que l'audit n'a pas specifie. Ce test rend la limite
    visible au lieu de la laisser dormir.
    """
    from agents.research_engine import _relevant

    assert not _relevant(MISLEADING, REAL_STATEMENT), "enonce de 13 mots : rejetee"
    assert _relevant(MISLEADING, STATEMENT), (
        "enonce de 6 mots : la meme source trompeuse repasse. "
        "Limite connue, non corrigee dans cette phase.")


def test_the_correction_did_not_make_the_filter_permissive():
    """La couverture SEULE, calculee sur le document entier, serait pire que
    ce qu'elle remplace : un digest citant tous les mots de l'enonce dans
    des paragraphes sans rapport scorait 0.77. C'est la fenetre par phrase
    qui rend la couverture sure."""
    from agents.research_engine import _relevant

    kitchen_sink = {
        "title": "Weekly engineering digest",
        "text": ("Monday: a user asked about export formats. "
                 "Tuesday: automated builds failed again. "
                 "Wednesday: the financial team shipped something. "
                 "Thursday: someone kept a spreadsheet of flaky tests. "
                 "Friday: compiling the kernel was slow.")}

    assert not _relevant(kitchen_sink, REAL_STATEMENT), (
        "tous les mots de l'enonce sont presents, mais jamais dans une meme "
        "phrase : ce n'est pas le meme sujet")


def test_the_threshold_boundary_is_exactly_where_it_is_specified():
    """CAS D -- comportement a la frontiere de 0.30.

    L'enonce reel porte 13 mots de contenu, donc 0.30 exige 4 mots
    partages : 3 mots donnent 0.2308 (rejete), 4 donnent 0.3077 (accepte).
    Les deux phrases ci-dessous ne different que d'un mot -- "financial" --
    et tombent de part et d'autre.

    Ce test echouerait si le seuil bougeait dans un sens ou dans l'autre.
    """
    from agents.evidence_engine import content_words
    from agents.research_engine import MIN_PROBLEM_COVERAGE, _relevant

    problem_words = content_words({"title": REAL_STATEMENT, "text": ""})
    assert len(problem_words) == 13, "la frontiere ci-dessous depend de cette taille"

    below = {"title": "Notes", "text": "The user asked to export a summary today."}
    above = {"title": "Notes", "text": "The user asked to export a financial summary today."}

    shared_below = problem_words & content_words({"title": below["text"], "text": ""})
    shared_above = problem_words & content_words({"title": above["text"], "text": ""})

    assert len(shared_below) == 3 and len(shared_above) == 4
    assert len(shared_below) / 13 < MIN_PROBLEM_COVERAGE <= len(shared_above) / 13

    assert not _relevant(below, REAL_STATEMENT), "0.2308 < 0.30"
    assert _relevant(above, REAL_STATEMENT), "0.3077 >= 0.30"


def test_an_off_topic_source_is_still_rejected():
    from agents.research_engine import _relevant

    assert not _relevant(IRRELEVANT_SOURCE, STATEMENT)
    assert not _relevant({"title": "Kubernetes manifests",
                          "text": "Pricing the tiers directly from the manifests."},
                         STATEMENT)


def test_a_single_shared_word_is_never_enough():
    """La garde MIN_SHARED_CONTENT_WORDS >= 2 est conservee intacte."""
    from agents.research_engine import _relevant

    one_word = {"title": "Quarterly financial outlook",
                "text": "Financial markets moved sharply this quarter."}

    assert not _relevant(one_word, "financial")


def test_relevance_of_a_source_ignores_every_other_axis():
    """_relevant() est du code neuf : il pourrait lire des champs qu'il ne
    devait pas. Il ne lit que title et text."""
    from agents.research_engine import _relevant

    base = {"title": "Automated financial report exports",
            "text": "Compiling financial reports manually in spreadsheets is slow."}
    off = {"title": "Ten facts about cats", "text": "Cats sleep a lot."}
    axes = {"business_value": 100.0, "qualification": "EXCEPTIONAL",
            "epistemic": {"state": "SUPPORTED"},
            "scores": {"OPPORTUNITY": 100.0, "EPISTEMIC_STRENGTH": 100.0},
            "priority_band": "A_EXPLOITER", "rank_within_band": 1,
            "source_quality": 1.0, "opportunity_signal_score": 100.0,
            "views": 90_000_000, "likes": 8_000_000}

    assert _relevant(dict(base, **axes), STATEMENT) == _relevant(base, STATEMENT) is True
    assert _relevant(dict(off, **axes), STATEMENT) == _relevant(off, STATEMENT) is False


def test_no_problem_statement_means_no_relevance_claim():
    """Sans texte de reference, on ne peut rien affirmer -- surtout pas que
    la source est pertinente."""
    from agents.research_engine import _relevant

    assert not _relevant(PRICED_SOURCE, None)
    assert not _relevant(PRICED_SOURCE, "")
    assert not _relevant(PRICED_SOURCE, "the a of and")  # que des mots-outils


def test_the_research_path_no_longer_uses_the_symmetric_jaccard():
    """Comportemental : le module n'importe plus relevance()/MIN_RELEVANCE,
    dont l'asymetrie etait la cause racine. Les quatre autres consommateurs
    continuent de les utiliser -- ils ne sont pas concernes."""
    import agents.research_engine as research_engine

    assert not hasattr(research_engine, "relevance")
    assert not hasattr(research_engine, "MIN_RELEVANCE")
    assert research_engine.MIN_PROBLEM_COVERAGE == 0.30


def test_the_global_threshold_was_not_moved():
    """Le correctif est local : le seuil generique reste a sa valeur."""
    from agents.evidence_engine import MIN_RELEVANCE as GLOBAL_THRESHOLD

    assert GLOBAL_THRESHOLD == 0.12
