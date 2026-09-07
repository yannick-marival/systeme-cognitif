"""Le moteur de pertinence ne doit jamais devenir un moteur de classement.

    PERTINENCE        ce signal parle-t-il du probleme detecte ?
    BUSINESS VALUE    si le probleme est reel, que vaut-il ?
    EPISTEMIC         quelles preuves avons-nous ?
    RANKING           a quoi donner notre attention maintenant ?

Quatre axes, quatre questions. Ces tests figent le premier et verifient
qu'aucun des trois autres -- ni la popularite -- ne le contamine.

Ils sont ecrits AVANT l'ouverture des sources sociales, precisement
parce que c'est en branchant TikTok, YouTube ou Reddit qu'on serait
tente de laisser des vues et des likes entrer dans la pertinence. Le
jour ou quelqu'un le fera, ces tests doivent tomber.
"""
import inspect

import pytest

from agents import evidence_engine
from agents.evidence_engine import (
    MIN_RELEVANCE,
    MIN_SHARED_CONTENT_WORDS,
    content_words,
    relevance,
)
from agents.evidence_quality_gate import RELEVANCE_FLOOR

PROBLEM = {
    "title": ("Users keep asking for automated financial report exports because "
              "manually compiling reports in spreadsheets is too time-consuming."),
    "text": "",
}

ON_TOPIC = {
    "title": "Automating financial report exports",
    "text": "Compiling financial reports manually in spreadsheets wastes user time.",
}
OFF_TOPIC = {
    "title": "I quit my job to travel the world",
    "text": "Ten lessons from two years on the road.",
}

# Tout ce qu'un futur collecteur social pourrait attacher a un contenu.
VIRAL = {"views": 90_000_000, "likes": 8_000_000, "comments": 1_200_000,
         "shares": 2_000_000, "engagement_rate": 0.94, "trending_rank": 1}
IGNORED = {"views": 1, "likes": 0, "comments": 0, "shares": 0,
           "engagement_rate": 0.0, "trending_rank": 999_999}

# Tout ce que les autres moteurs du projet produisent deja.
STRONG_AXES = {
    "business_value": 100.0, "qualification": "EXCEPTIONAL",
    "epistemic_confidence": 100.0,
    "epistemic": {"state": "SUPPORTED"},
    "scores": {"OPPORTUNITY": 100.0, "EPISTEMIC_STRENGTH": 100.0},
    "priority_band": "A_EXPLOITER", "rank_within_band": 1,
    "source_quality": 1.0, "relevance_score": 1.0,
    "opportunity_signal_score": 100.0,
}
WEAK_AXES = {
    "business_value": 0.0, "qualification": "LOW",
    "epistemic_confidence": 0.0,
    "epistemic": {"state": "UNKNOWN"},
    "scores": {"OPPORTUNITY": 0.0, "EPISTEMIC_STRENGTH": 0.0},
    "priority_band": "ECARTEE", "rank_within_band": 999,
    "source_quality": 0.0, "relevance_score": 0.0,
    "opportunity_signal_score": 0.0,
}


def is_relevant(source):
    score, shared = relevance(PROBLEM, source)
    return score >= MIN_RELEVANCE and len(shared) >= MIN_SHARED_CONTENT_WORDS


def score_of(source):
    return relevance(PROBLEM, source)[0]


# --- Cas A / B / C : la pertinence suit le sujet, pas l'audience ------------

def test_A_a_signal_about_the_problem_is_relevant():
    assert is_relevant(ON_TOPIC)


def test_B_massively_popular_noise_stays_irrelevant():
    """48 millions de vues ne rendent pas un contenu pertinent."""
    assert not is_relevant(dict(OFF_TOPIC, **VIRAL))


def test_C_an_obscure_but_on_topic_signal_stays_relevant():
    """Trois vues ne rendent pas un contenu hors sujet."""
    assert is_relevant(dict(ON_TOPIC, **IGNORED))


# --- Cas H : le meme contenu, deux audiences -------------------------------

def test_H_identical_content_scores_identically_whatever_its_audience():
    viral = dict(ON_TOPIC, **VIRAL)
    ignored = dict(ON_TOPIC, **IGNORED)

    assert score_of(viral) == score_of(ignored) == score_of(ON_TOPIC)


def test_H_popularity_never_rescues_an_off_topic_signal():
    """Le test qui empeche le radar a bruit : aucun niveau d'engagement ne
    doit faire franchir le seuil a un contenu hors sujet."""
    for engagement in (0, 1_000, 1_000_000, 10_000_000_000):
        loud = dict(OFF_TOPIC, views=engagement, likes=engagement, shares=engagement)
        assert not is_relevant(loud), "la viralite n'est pas de la pertinence"


# --- Cas E / F / G : les autres axes n'entrent pas --------------------------

def test_E_business_value_does_not_create_relevance():
    assert not is_relevant(dict(OFF_TOPIC, **STRONG_AXES))


def test_F_strong_evidence_does_not_create_relevance():
    strong_evidence = dict(OFF_TOPIC, epistemic={"state": "SUPPORTED"},
                           scores={"EPISTEMIC_STRENGTH": 99.0, "OPPORTUNITY": 99.0})
    assert not is_relevant(strong_evidence)


def test_G_weak_evidence_does_not_destroy_relevance():
    """Pertinence et certitude sont deux axes : un signal pertinent dont on
    ne sait rien reste pertinent."""
    unknown = dict(ON_TOPIC, epistemic={"state": "UNKNOWN"},
                   scores={"EPISTEMIC_STRENGTH": 0.0, "OPPORTUNITY": 0.0})
    assert is_relevant(unknown)


def test_no_other_axis_moves_the_score_in_either_direction():
    """Test d'isolation complet : on injecte TOUS les champs produits par
    les autres moteurs, au maximum puis au minimum. Le score ne bouge pas."""
    assert score_of(dict(ON_TOPIC, **STRONG_AXES)) == \
           score_of(dict(ON_TOPIC, **WEAK_AXES)) == \
           score_of(ON_TOPIC)


def test_relevance_reads_only_the_title_and_the_text():
    """Comportemental : deux sources dont SEULS title/text coincident
    obtiennent le meme score, quels que soient leurs autres champs."""
    a = dict(ON_TOPIC, platform="youtube", source="youtube", url="https://y.example/1",
             date="2020-01-01", origin="channel:A", **VIRAL)
    b = dict(ON_TOPIC, platform="reddit", source="reddit", url="https://r.example/2",
             date="2026-09-05", origin="sub:B", **IGNORED)

    assert relevance(PROBLEM, a) == relevance(PROBLEM, b)


# --- La pertinence n'est pas un classement ----------------------------------

def test_relevance_produces_no_band_and_no_priority():
    """La sortie est un score et un ensemble de mots partages. Rien qui
    ressemble a une bande, un rang ou une priorite."""
    score, shared = relevance(PROBLEM, ON_TOPIC)

    assert isinstance(score, float) and 0.0 <= score <= 1.0
    assert isinstance(shared, set)
    assert all(isinstance(word, str) for word in shared)


def test_the_relevance_engine_imports_no_other_axis():
    """Comportemental sur les dependances reelles du module, pas sur son
    texte : le moteur ne doit importer aucun moteur d'axe."""
    imported = {name for name, value in vars(evidence_engine).items()
                if inspect.ismodule(value)}
    forbidden = {"business_qualification", "ranking_engine", "evidence_update",
                 "opportunity_consolidation", "evidence_quality_gate",
                 "source_reputation", "business_analysis"}

    assert not (imported & forbidden), "le moteur de pertinence doit rester en amont"


def test_relevance_is_symmetric():
    """Propriete du contrat actuel : relevance(a,b) == relevance(b,a).
    Elle est correcte entre deux articles et c'est precisement ce qui la
    rend inadaptee a la comparaison enonce-vs-document (cf. audit)."""
    assert relevance(PROBLEM, ON_TOPIC) == relevance(ON_TOPIC, PROBLEM)


def test_relevance_is_deterministic():
    assert [relevance(PROBLEM, ON_TOPIC) for _ in range(5)].count(
        relevance(PROBLEM, ON_TOPIC)) == 5


# --- Les deux seuils doivent rester synchronises ---------------------------

def test_the_two_relevance_thresholds_stay_in_sync():
    """DEFAUT LATENT MESURE PAR L'AUDIT.

    evidence_quality_gate.RELEVANCE_FLOOR est un litteral 0.12 declare
    localement ; il n'importe PAS evidence_engine.MIN_RELEVANCE. Les deux
    valent la meme chose aujourd'hui par entretien manuel, pas par
    construction. Modifier l'une desynchronise silencieusement l'autre :
    le Quality Gate jugerait alors la pertinence selon une regle que le
    moteur de pertinence n'applique plus.

    Ce test ne corrige pas le doublon -- corriger le Quality Gate est hors
    perimetre. Il rend la desynchronisation impossible a introduire sans
    la voir.
    """
    assert RELEVANCE_FLOOR == MIN_RELEVANCE, (
        "les deux seuils de pertinence ont diverge : "
        "evidence_engine.MIN_RELEVANCE={} vs evidence_quality_gate.RELEVANCE_FLOOR={}"
        .format(MIN_RELEVANCE, RELEVANCE_FLOOR))


# --- Cas D : le defaut connu, caracterise et non masque --------------------

def test_D_misleading_keywords_are_currently_accepted_known_defect():
    """CARACTERISATION D'UN DEFAUT, PAS D'UN COMPORTEMENT SOUHAITE.

    "Financial reports are important for firms." ne decrit aucun probleme
    d'export automatise. Elle partage 2 mots de contenu avec l'enonce et
    obtient 0.1250, juste au-dessus du seuil de 0.12 -- parce que le
    Jaccard recompense la BRIEVETE : cette source est courte, donc son
    union avec l'enonce est petite.

    Pendant ce temps, des sources authentiquement pertinentes mais longues
    sont rejetees (cf. test_end_to_end_chain). Le moteur ne manque pas
    seulement de rappel : il est inverse.

    Ce test echouera quand la metrique sera corrigee. C'est voulu : il
    force a revenir ici plutot que de laisser le defaut se perdre.
    """
    misleading = {"title": "Financial reports matter",
                  "text": "Financial reports are important for firms."}
    score, shared = relevance(PROBLEM, misleading)

    assert len(shared) == 2, "deux mots de contenu partages seulement"
    assert score >= MIN_RELEVANCE, "accepte aujourd'hui -- c'est le defaut"
    assert len(content_words(misleading)) < 10, (
        "et il n'est accepte que parce que la source est courte")


def test_D_the_same_misleading_content_is_rejected_once_it_gets_longer():
    """Preuve que le cas D depend de la LONGUEUR et non du sujet : on
    allonge le meme contenu hors sujet sans rien changer a son propos."""
    padding = " ".join("vx{}k".format(c) for c in "abcdefghijklmnopqrstuvwxyz")
    short = {"title": "Financial reports matter",
             "text": "Financial reports are important for firms."}
    long = dict(short, text=short["text"] + " " + padding)

    assert relevance(PROBLEM, short)[1] == relevance(PROBLEM, long)[1], \
        "exactement les memes mots partages"
    assert score_of(short) >= MIN_RELEVANCE
    assert score_of(long) < MIN_RELEVANCE, (
        "meme contenu, meme sujet, seule la longueur change : la decision "
        "s'inverse. Le moteur mesure la brievete, pas la topicalite.")
