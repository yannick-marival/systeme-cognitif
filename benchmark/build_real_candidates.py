"""Phase 18 -- annote les candidats REELS issus de la collecte ciblee.

Les labels ci-dessous ont ete decides en LISANT les documents, avant tout
calcul de score. Aucun label ne depend de Jaccard ni d'Option D : le script
calcule les statistiques APRES avoir fige l'annotation.

Regle appliquee pour `relevant` :
  le document parle-t-il de produire, exporter ou automatiser des rapports
  financiers/comptables, ou de la penibilite de le faire a la main ?
"""
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.evidence_engine import content_words
from agents.research_engine import _SENTENCE_SPLIT

HERE = Path(__file__).parent
RAW = json.loads((HERE / "_harvest_raw.json").read_text(encoding="utf-8"))

S1 = ("Users keep asking for automated financial report exports because "
      "manually compiling reports in spreadsheets is too time-consuming.")
PW = content_words({"title": S1, "text": ""})

# (id, label, type, ancre verbatim du gold, opportunite, signal, justification)
ANNOTATIONS = [
    ("github_def6b89776fa", "relevant", "direct", "plans each quarter in a spreadsheet", True, "DOULEUR",
     "Enonce explicitement la planification financiere faite a la main dans un tableur, "
     "avec ajustement manuel : c'est exactement la douleur du probleme."),
    ("hackernews_b25871476256", "relevant", "supporting", "A stale Excel filter", True, "DOULEUR",
     "Decrit les modes d'echec du reporting financier sous Excel et l'outil qui l'automatise."),
    ("github_b5a7d547d687", "relevant", "supporting", "managed manually, accounting can quickly become", True, "DOULEUR",
     "Affirme que la gestion comptable manuelle devient chronophage, et presente l'automatisation."),
    ("github_51a2111c8936", "relevant", "supporting", "compiling easy-to-read rep", True, "BESOIN",
     "Automatisation du calcul et de la compilation de rapports fiscaux : meme tache, domaine adjacent."),
    ("github_5e2d4c15916a", "relevant", "contextual", "reconciliation, and reporting", False, None,
     "Programme de conception d'un systeme de reporting financier operationnel. Lie au sujet "
     "sans decrire la douleur."),
    ("github_9a6e638f158d", "relevant", "contextual", "financial files", False, None,
     "Ingestion automatisee de fichiers financiers CSV/XLS : maillon de l'automatisation, "
     "pas la production de rapports."),

    ("github_7cf84f09287e", "ambiguous", None, None, False, None,
     "Journal de developpement d'une application de finances personnelles : le sujet touche "
     "aux rapports financiers sans traiter la douleur decrite."),
    ("github_c854117ed3fe", "ambiguous", None, None, False, None,
     "Coherence du reporting financier d'un logiciel, pas production de rapports par des humains."),
    ("github_0ec4a6b3e449", "ambiguous", None, None, False, None,
     "Un classeur financier sert d'artefact de planification : tableur present, douleur absente."),
    ("hackernews_0b8406909631", "ambiguous", None, None, False, None,
     "Finance personnelle avec import CSV/XLS : export financier present, contexte different."),

    ("github_8760d600f88c", "not_relevant", None, None, False, None,
     "Delais de contestation de chargebacks : paiements, pas production de rapports."),
    ("github_ce4b4f1fb08f", "not_relevant", None, None, False, None,
     "Retours fournisseurs dans un ERP."),
    ("github_c1ab904e853e", "not_relevant", None, None, False, None,
     "Digest d'outils CLI IA. Mots du probleme disperses sur 452 phrases sans rapport : "
     "vrai cas kitchen-sink REEL."),
]


def find_sentence(text, anchor):
    for s in _SENTENCE_SPLIT.split(text):
        if anchor in s:
            return re.sub(r"\s+", " ", s).strip()
    return None


cases, unrecoverable = [], []
for i, (sid, label, rtype, anchor, opp, sig, why) in enumerate(ANNOTATIONS, start=1):
    if sid not in RAW:
        unrecoverable.append((sid, "absent de la collecte"))
        continue
    a = RAW[sid]
    blob = "{}. {}".format(a["title"], a["text"])
    sents = [s.strip() for s in _SENTENCE_SPLIT.split(blob) if len(s.strip()) >= 10]
    words = len(content_words(a))

    gold, position = None, None
    if anchor:
        gold = find_sentence(blob, anchor)
        if gold is None:
            unrecoverable.append((sid, "ancre gold introuvable : " + anchor))
            continue
        for k, s in enumerate(sents):
            if anchor in s:
                position = k
                break

    # famille decidee par la STRUCTURE du document, pas par un score
    if label == "ambiguous":
        family = "AMBIGUOUS"
    elif label == "not_relevant":
        family = "TN_KITCHEN_SINK" if len(sents) > 200 else "TN_LEXICAL"
    elif words > 100 and position is not None and position >= 3 and len(sents) >= 15:
        family = "TP_BURIED"
    elif words > 100:
        family = "TP_LONG"
    else:
        family = "TP_SHORT"

    local_cov = None
    if gold:
        local_cov = len(PW & content_words({"title": gold, "text": ""})) / len(PW)

    cases.append({
        "id": "real_%03d" % i,
        "family": family,
        "problem_statement": S1,
        "problem_statement_origin": "pipeline",
        "source_id": sid,
        "source_title": a["title"],
        "source_text": a["text"],
        "source_url": a.get("url", ""),
        "source_platform": a.get("platform", ""),
        "source_date": a.get("date"),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "retrieval_method": "agents.collectors (github/hackernews), requete derivee de S1",
        "label": label,
        "relevance_type": rtype,
        "gold_sentence": gold,
        "opportunity_relevant": opp,
        "opportunity_signal": sig,
        "annotator": "claude",
        "annotator_confidence": 1.0 if label != "ambiguous" else 0.5,
        "synthetic": False,
        "rationale": why,
        "buried_stats": {
            "document_content_words": words,
            "sentence_count": len(sents),
            "signal_position": position,
            "signal_relative_position": round(position / len(sents), 3) if position is not None else None,
            "gold_local_coverage": round(local_cov, 4) if local_cov is not None else None,
        },
        "bias_control": {
            "identified_by": "lecture du contenu du document",
            "depended_on_jaccard": False,
            "depended_on_option_d": False,
            "annotatable_without_engine_scores": True,
        },
    })

for c in cases:
    if c["gold_sentence"]:
        blob = re.sub(r"\s+", " ", "{}. {}".format(c["source_title"], c["source_text"]))
        assert c["gold_sentence"] in blob, "gold non verbatim : " + c["id"]

out = {
    "manifest": {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n": len(cases),
        "all_real": True,
        "harvest": "collecte ciblee sur S1 via les collecteurs du projet (github, hackernews)",
        "harvest_size": len(RAW),
        "problem_statement": S1,
        "note": "Aucun texte n'a ete modifie, allonge ou insere. Les documents sont pris tels quels.",
    },
    "cases": cases,
    "unrecoverable": [{"source_id": s, "reason": r} for s, r in unrecoverable],
}
(HERE / "real_candidates.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

lines = []
for c in cases:
    payload = json.dumps({k: c[k] for k in ("id", "label", "relevance_type",
                                            "opportunity_relevant", "gold_sentence")},
                         sort_keys=True, ensure_ascii=False)
    lines.append("%s  %s" % (hashlib.sha256(payload.encode("utf-8")).hexdigest(), c["id"]))
(HERE / "real_label_commit.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

from collections import Counter
print("candidats reels annotes :", len(cases), "| non recuperables :", len(unrecoverable))
for fam, n in sorted(Counter(c["family"] for c in cases).items()):
    print("  %-18s %d" % (fam, n))
print()
print("=== statistiques 'buried' des vrais cas ===")
for c in cases:
    b = c["buried_stats"]
    if b["signal_position"] is not None:
        print("  %-9s %-11s %4dm %3dp | signal %3d/%-3d (%.0f%%) | couverture locale %.4f"
              % (c["id"], c["family"], b["document_content_words"], b["sentence_count"],
                 b["signal_position"], b["sentence_count"],
                 100 * b["signal_relative_position"], b["gold_local_coverage"]))
for s, r in unrecoverable:
    print("  NON RECUPERABLE :", s, "->", r)
