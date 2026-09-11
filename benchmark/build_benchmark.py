"""Phase 17 -- construit et annote le benchmark de pertinence.

ORDRE IMPOSE : ce script ecrit les cas ET leurs labels, puis fige les labels
par empreinte. Il n'appelle AUCUN des deux algorithmes. Le scoring vit dans
run_relevance_benchmark.py et s'execute apres.

Deterministe, hors reseau, reproductible : tout provient de memory/.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent.parent
OUT = Path(__file__).parent

ART = {a["id"]: a for a in json.loads((ROOT / "memory/articles.json").read_text(encoding="utf-8"))}
COLL = {a["id"]: a for a in json.loads((ROOT / "memory/collected_articles.json").read_text(encoding="utf-8"))}

# --- Enonces de probleme -----------------------------------------------------
# S1 est produit par le pipeline (opportunity_validation, extrait de a05).
# S2 est repris verbatim d'un article reel (a20) faute d'un second enonce
# pipeline exploitable : 8 des 10 opportunites reelles ont un enonce de 1 a 5
# mots, ce sont les pieges lexicaux du corpus.
S1 = ("Users keep asking for automated financial report exports because "
      "manually compiling reports in spreadsheets is too time-consuming.")
S2 = "Manually reconciling invoices takes our AP team 3 full days each month"

# --- Prose reelle, hors sujet, servant de rembourrage ------------------------
# On n'invente pas de texte de remplissage : on reutilise le corps de vraies
# issues GitHub sans rapport (QA de completude de chapitres d'un livre).
FILLER_IDS = ["github_0722dd1bffae", "github_a9fdc374373f", "github_a2e5443c1492",
              "github_2b66dcca20b5", "github_5bb822e62887", "github_43ad45976c01",
              "github_eb2ff822f9fe", "github_6ce2fe1fa6fc", "github_955f1e08d90a",
              "github_8037b4691661", "github_386e4f03bc98", "github_715cf22ef518"]
FILLER = [COLL[i]["text"] for i in FILLER_IDS if i in COLL]


def filler(n_chunks, offset=0):
    picked = [FILLER[(offset + k) % len(FILLER)] for k in range(n_chunks)]
    return " ".join(picked)


cases = []


def add(family, statement, source, label, *, synthetic, relevance_type=None,
        gold=None, opportunity=False, signal=None, rationale="", notes="",
        derived_from=None, stmt_origin="pipeline"):
    idx = len(cases) + 1
    cases.append({
        "id": "bench_%03d" % idx,
        "family": family,
        "problem_statement": statement,
        "problem_statement_origin": stmt_origin,
        "source_id": source["id"],
        "source_title": source.get("title", ""),
        "source_text": source.get("text", ""),
        "label": label,
        "relevance_type": relevance_type,
        "gold_sentence": gold,
        "opportunity_relevant": opportunity,
        "opportunity_signal": signal,
        "annotator": "claude",
        "annotator_confidence": 1.0 if family != "AMBIGUOUS" else 0.5,
        "synthetic": synthetic,
        "derived_from": derived_from,
        "rationale": rationale,
        "notes": notes,
    })


def syn(sid, title, text):
    return {"id": sid, "title": title, "text": text}


# =============================================================================
# TP_SHORT (20) -- vrais positifs courts. Attaque Option D.
# =============================================================================
SHORT_REAL = [
    ("a01", "direct", True, "DOULEUR", "Decrit exactement la douleur : compiler des rapports financiers a la main."),
    ("a02", "direct", True, "DOULEUR", "Meme douleur, formulee via l'outil (Excel) plutot que via la tache."),
    ("a03", "supporting", True, "BESOIN", "Annonce un outil qui automatise la generation de rapports financiers."),
    ("a04", "supporting", False, None, "Offre d'emploi revelant que le processus manuel existe en entreprise."),
    ("a05", "direct", True, "BESOIN", "Demande explicite d'export CSV pour rapports financiers automatises."),
    ("a06", "direct", True, "BESOIN", "Question directe sur l'automatisation des rapports financiers mensuels."),
    ("a15", "direct", True, "BESOIN", "Cherche une alternative a la construction manuelle de rapports."),
    ("a16", "supporting", True, "COMMERCIALE", "Temoignage client chiffre sur un outil resolvant ce probleme."),
]
for sid, rtype, opp, sig, why in SHORT_REAL:
    add("TP_SHORT", S1, ART[sid], "relevant", synthetic=False,
        relevance_type=rtype, gold=ART[sid]["title"], opportunity=opp, signal=sig, rationale=why)

for sid, rtype, why in [
    ("youtube_a6ca518ae8f1", "direct", "Traite de la dependance aux tableurs et des processus manuels."),
    ("youtube_5bc21b7c6470", "supporting", "Processus manuels chronophages et sujets aux erreurs."),
]:
    add("TP_SHORT", S1, COLL[sid], "relevant", synthetic=False,
        relevance_type=rtype, gold=COLL[sid]["title"], opportunity=True, signal="DOULEUR", rationale=why)

add("TP_SHORT", S2, ART["a20"], "relevant", synthetic=False, relevance_type="direct",
    gold=ART["a20"]["title"], opportunity=True, signal="DOULEUR",
    stmt_origin="authored", rationale="Enonce et source sont le meme fait rapporte.")
add("TP_SHORT", S2, COLL["youtube_521a70dd8049"], "relevant", synthetic=False,
    relevance_type="supporting", gold=COLL["youtube_521a70dd8049"]["title"],
    opportunity=True, signal="BESOIN", stmt_origin="authored",
    rationale="Compare facturation manuelle et automatisee : directement sur le sujet.")

SHORT_SYN = [
    ("Finance team still exports reports by hand",
     "Our finance users spend days compiling financial reports manually in spreadsheets."),
    ("Automating the monthly financial close",
     "Compiling financial reports manually in spreadsheets is too time-consuming for users."),
    ("Report export automation request",
     "Users keep asking for an automated export of financial reports."),
    ("Spreadsheet reporting is killing us",
     "We waste time compiling financial reports manually; an automated export would help users."),
    ("Why we built financial report exports",
     "Manually compiling financial reports in spreadsheets wasted our users' time."),
    ("Monthly reporting pain",
     "Every month users compile financial reports manually in spreadsheets."),
    ("Export automation for accounting reports",
     "Automated financial report exports save users from manual spreadsheet compiling."),
    ("Manual financial reporting survey",
     "Most users still report compiling financial spreadsheets manually each month."),
]
for i, (t, tx) in enumerate(SHORT_SYN):
    s = syn("syn_short_%02d" % i, t, tx)
    add("TP_SHORT", S1, s, "relevant", synthetic=True, relevance_type="direct",
        gold=tx, opportunity=True, signal="DOULEUR",
        rationale="Construit court et explicitement sur le sujet.")

# =============================================================================
# TP_LONG (20) -- vrais positifs longs. Attaque le Jaccard.
# Aucun document reel long ET pertinent n'existe dans le depot : les 16 docs
# de plus de 100 mots portent tous sur la QA de chapitres d'un livre. Ces cas
# sont donc TOUS synthetic_from_real -- une phrase pertinente reelle ou
# construite, noyee dans de la vraie prose hors sujet.
# =============================================================================
LONG_SEEDS = [ART[i]["title"] + ". " + ART[i]["text"] for i in
              ["a01", "a02", "a03", "a05", "a06", "a15", "a16", "a04"]] + \
             [t + ". " + tx for t, tx in SHORT_SYN[:4]]
for i in range(20):
    seed = LONG_SEEDS[i % len(LONG_SEEDS)]
    body = seed + " " + filler(1, offset=i)
    s = syn("syn_long_%02d" % i, "Engineering notes and release log", body)
    add("TP_LONG", S1, s, "relevant", synthetic=True, relevance_type="direct",
        gold=seed.split(". ")[0] + ".", opportunity=True, signal="DOULEUR",
        derived_from=FILLER_IDS[i % len(FILLER_IDS)],
        rationale="Phrase pertinente reelle placee en tete d'un document long hors sujet.",
        notes="synthetic_from_real : rembourrage = corps d'une vraie issue GitHub sans rapport.")

# =============================================================================
# TP_BURIED (15) -- phrase pertinente noyee. Coeur d'Option D.
# =============================================================================
for i in range(15):
    seed = LONG_SEEDS[i % len(LONG_SEEDS)]
    gold = seed.split(". ")[0] + "."
    body = filler(2, offset=i) + " " + gold + " " + filler(2, offset=i + 3)
    s = syn("syn_buried_%02d" % i, "Weekly changelog", body)
    add("TP_BURIED", S1, s, "relevant", synthetic=True, relevance_type="direct",
        gold=gold, opportunity=True, signal="DOULEUR",
        derived_from=FILLER_IDS[i % len(FILLER_IDS)],
        rationale="Une seule phrase couvrante, enfouie au milieu de prose reelle hors sujet.")

# =============================================================================
# TN_LEXICAL (20) -- vocabulaire proche, sujet different. Tous reels.
# =============================================================================
LEX_REAL = [
    ("youtube_2e58c2493c72", "Paie, pas rapports financiers."),
    ("youtube_3cf2a7790b62", "Couts de main d'oeuvre en commerce de detail."),
    ("youtube_9fc9e37a78ff", "Inventaire en clinique veterinaire."),
    ("youtube_c12b61b29983", "Releves de carte bancaire, pas production de rapports."),
    ("youtube_df8de9b93f25", "Bases de comptabilite generale."),
    ("youtube_3a85be583e8e", "Discours general sur l'automatisation."),
    ("youtube_351f185f0a5c", "Automatisation de petite entreprise en general."),
    ("youtube_cabaf908972c", "Automatisation et travail manuel en PME, sans rapports."),
    ("youtube_132060210df4", "Construction de systemes d'entreprise."),
    ("youtube_2468e60d1568", "Automatisation du commerce de detail."),
    ("youtube_782f590c7710", "Anecdote sur Elon Musk."),
    ("youtube_7d26062065b2", "Machine a fabriquer des appalams."),
    ("hackernews_8fa22be65037", "Agent IA pour se faire payer plus vite."),
    ("hackernews_2d5c129116ad", "Deplateformisation LinkedIn."),
    ("hackernews_a78349180d9b", "Fiscalite Web3."),
]
for sid, why in LEX_REAL:
    add("TN_LEXICAL", S1, COLL[sid], "not_relevant", synthetic=False, rationale=why)
for sid in ["a07", "a08", "a09", "a10", "a11"]:
    add("TN_LEXICAL", S1, ART[sid], "not_relevant", synthetic=False,
        rationale="Piege lexical historique du corpus : partage AI/agent/business, pas le sujet.")

# =============================================================================
# TN_KITCHEN_SINK (15) -- mots du probleme disperses, aucune phrase sur le sujet.
# =============================================================================
SCATTER = [
    "Monday: a user asked about export formats.",
    "Tuesday: automated builds failed again.",
    "Wednesday: the financial team shipped a patch.",
    "Thursday: someone kept a spreadsheet of flaky tests.",
    "Friday: compiling the kernel was slow.",
    "Saturday: the report of the incident is pending.",
    "Sunday: time was wasted on manually restarting nodes.",
]
for i in range(15):
    order = SCATTER[i % len(SCATTER):] + SCATTER[:i % len(SCATTER)]
    body = " ".join(order) + " " + filler(1, offset=i)
    s = syn("syn_ks_%02d" % i, "Weekly engineering digest", body)
    add("TN_KITCHEN_SINK", S1, s, "not_relevant", synthetic=True,
        derived_from=FILLER_IDS[i % len(FILLER_IDS)],
        rationale="Tous les mots de l'enonce apparaissent, jamais dans une meme phrase, "
                  "et aucune phrase ne traite du probleme.")

# =============================================================================
# AMBIGUOUS (10) -- domaine adjacent, desaccord raisonnable entre annotateurs.
# =============================================================================
for sid in ["a12", "a13", "a14"]:
    add("AMBIGUOUS", S1, ART[sid], "ambiguous", synthetic=False,
        rationale="Plateforme de reporting IA : 'reporting' present, mais communique produit, "
                  "pas description du probleme d'export financier.")
AMB_SYN = [
    ("Automated laboratory report exports",
     "Researchers keep asking for automated laboratory report exports because manually "
     "compiling results in spreadsheets is too time-consuming."),
    ("Automated payroll report exports",
     "Payroll teams keep asking for automated report exports because compiling payroll "
     "spreadsheets manually is too time-consuming."),
    ("Invoice reconciliation automation",
     "Finance users keep asking for automated invoice reconciliation instead of compiling "
     "spreadsheets manually."),
    ("Tax filing report generation",
     "Accountants compile tax filing reports manually in spreadsheets every quarter."),
    ("Sales dashboard exports",
     "Sales users keep asking for automated dashboard exports because compiling numbers "
     "manually is time-consuming."),
    ("Regulatory reporting burden",
     "Compliance teams spend days compiling regulatory reports manually in spreadsheets."),
    ("Budget consolidation spreadsheets",
     "Controllers keep compiling budget consolidation spreadsheets manually each month."),
]
for i, (t, tx) in enumerate(AMB_SYN):
    s = syn("syn_amb_%02d" % i, t, tx)
    add("AMBIGUOUS", S1, s, "ambiguous", synthetic=True,
        rationale="Structure identique a l'enonce mais domaine adjacent : deux annotateurs "
                  "competents peuvent legitimement diverger.")

# =============================================================================
# Verifications, ecriture, gel des labels
# =============================================================================
assert len(cases) == 100, len(cases)
for c in cases:
    if c["gold_sentence"]:
        blob = "{}. {}".format(c["source_title"], c["source_text"])
        assert c["gold_sentence"] in blob, "gold non verbatim : " + c["id"]

manifest = {
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "n": len(cases),
    "real": sum(1 for c in cases if not c["synthetic"]),
    "synthetic": sum(1 for c in cases if c["synthetic"]),
    "sources": ["memory/articles.json", "memory/collected_articles.json"],
    "network_required": False,
    "problem_statements": {"S1": S1, "S2": S2},
    "frozen_parameters": {"MIN_RELEVANCE": 0.12, "MIN_PROBLEM_COVERAGE": 0.30,
                          "MIN_SHARED_CONTENT_WORDS": 2},
}
(OUT / "relevance_benchmark.json").write_text(
    json.dumps({"manifest": manifest, "cases": cases}, indent=2, ensure_ascii=False),
    encoding="utf-8")

lines = []
for c in cases:
    payload = json.dumps({k: c[k] for k in
                          ("id", "label", "relevance_type", "opportunity_relevant", "gold_sentence")},
                         sort_keys=True, ensure_ascii=False)
    lines.append("%s  %s" % (hashlib.sha256(payload.encode("utf-8")).hexdigest(), c["id"]))
(OUT / "label_commit.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

from collections import Counter
print("cas :", len(cases), "| reels :", manifest["real"], "| synthetiques :", manifest["synthetic"])
for fam, n in Counter(c["family"] for c in cases).items():
    real = sum(1 for c in cases if c["family"] == fam and not c["synthetic"])
    print("  %-18s n=%-3d reels=%d" % (fam, n, real))
print("labels figes dans label_commit.txt")
