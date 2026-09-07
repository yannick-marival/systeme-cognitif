"""Phase 17 -- execute Jaccard et Option D sur le benchmark, a parametres figes.

N'ecrit rien dans le moteur de production. Appelle les fonctions reelles :
- Jaccard   : evidence_engine.relevance() + MIN_RELEVANCE / MIN_SHARED_CONTENT_WORDS
- Option D  : research_engine._relevant() tel quel

Verifie d'abord que les labels n'ont pas bouge depuis leur gel.
"""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.evidence_engine import (MIN_RELEVANCE, MIN_SHARED_CONTENT_WORDS,
                                    content_words, relevance)
from agents.research_engine import (MIN_PROBLEM_COVERAGE, _SENTENCE_SPLIT, _relevant)

HERE = Path(__file__).parent
data = json.loads((HERE / "relevance_benchmark.json").read_text(encoding="utf-8"))
cases, manifest = data["cases"], data["manifest"]

# --- 1. les labels n'ont pas bouge depuis le gel -----------------------------
committed = dict(reversed(l.split("  ")) for l in
                 (HERE / "label_commit.txt").read_text(encoding="utf-8").strip().splitlines())
for c in cases:
    payload = json.dumps({k: c[k] for k in
                          ("id", "label", "relevance_type", "opportunity_relevant", "gold_sentence")},
                         sort_keys=True, ensure_ascii=False)
    got = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    if committed[c["id"]] != got:
        sys.exit("LABEL MODIFIE APRES GEL : %s -- run invalide" % c["id"])
print("verification du gel des labels : %d/%d intacts\n" % (len(cases), len(cases)))


def jaccard(stmt, src):
    score, shared = relevance({"title": stmt, "text": ""}, src)
    return (score >= MIN_RELEVANCE and len(shared) >= MIN_SHARED_CONTENT_WORDS), score, len(shared)


def coverage_detail(stmt, src):
    pw = content_words({"title": stmt, "text": ""})
    text = "{}. {}".format(src.get("title", ""), src.get("text", ""))
    best = (0.0, 0, "")
    for s in _SENTENCE_SPLIT.split(text):
        if len(s.strip()) < 10:
            continue
        sh = pw & content_words({"title": s, "text": ""})
        if len(sh) > best[1]:
            best = (len(sh) / len(pw), len(sh), s.strip())
    return best


for c in cases:
    src = {"title": c["source_title"], "text": c["source_text"]}
    j_ok, j_score, j_shared = jaccard(c["problem_statement"], src)
    cov, cov_shared, best_sent = coverage_detail(c["problem_statement"], src)
    d_ok = _relevant(src, c["problem_statement"])
    c["scores"] = {
        "document_word_count": len(content_words(src)),
        "problem_word_count": len(content_words({"title": c["problem_statement"], "text": ""})),
        "jaccard_score": round(j_score, 4), "jaccard_shared_words": j_shared,
        "jaccard_decision": j_ok,
        "max_option_d_coverage": round(cov, 4), "option_d_shared_words": cov_shared,
        "option_d_decision": d_ok, "best_sentence": best_sent[:160],
        "gold_sentence_matched": (
            None if not c["gold_sentence"] or not d_ok
            else c["gold_sentence"].strip().rstrip(".") in best_sent or
                 best_sent.rstrip(".") in c["gold_sentence"]),
    }


def confusion(subset, key):
    tp = sum(1 for c in subset if c["label"] == "relevant" and c["scores"][key])
    fp = sum(1 for c in subset if c["label"] == "not_relevant" and c["scores"][key])
    fn = sum(1 for c in subset if c["label"] == "relevant" and not c["scores"][key])
    tn = sum(1 for c in subset if c["label"] == "not_relevant" and not c["scores"][key])
    return tp, tn, fp, fn


def prf(tp, fp, fn):
    p = tp / (tp + fp) if (tp + fp) else None
    r = tp / (tp + fn) if (tp + fn) else None
    f = 2 * p * r / (p + r) if (p and r) else None
    return p, r, f


def pct(x):
    return "N/A" if x is None else "%.1f%%" % (100 * x)


def wilson(k, n):
    if n == 0:
        return "N/A"
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return "[%.0f%%, %.0f%%]" % (100 * max(0, c - h), 100 * min(1, c + h))


scored = [c for c in cases if c["label"] != "ambiguous"]
amb = [c for c in cases if c["label"] == "ambiguous"]

print("=== 1. COMPOSITION ===")
print("  total %d | reels %d | synthetiques %d | ambigus %d (exclus des metriques)"
      % (len(cases), manifest["real"], manifest["synthetic"], len(amb)))
for fam in ("TP_SHORT", "TP_LONG", "TP_BURIED", "TN_LEXICAL", "TN_KITCHEN_SINK", "AMBIGUOUS"):
    sub = [c for c in cases if c["family"] == fam]
    print("    %-18s n=%-3d reels=%-3d synthetiques=%d"
          % (fam, len(sub), sum(1 for c in sub if not c["synthetic"]),
             sum(1 for c in sub if c["synthetic"])))

print("\n=== 2. MATRICES DE CONFUSION (n=%d, ambigus exclus) ===" % len(scored))
res = {}
for name, key in (("Jaccard", "jaccard_decision"), ("Option D", "option_d_decision")):
    tp, tn, fp, fn = confusion(scored, key)
    p, r, f = prf(tp, fp, fn)
    res[name] = (tp, tn, fp, fn, p, r, f)
    print("  %-9s TP=%-3d TN=%-3d FP=%-3d FN=%-3d" % (name, tp, tn, fp, fn))

print("\n=== 3. METRIQUES GLOBALES ===")
print("  %-20s %12s %12s" % ("", "Jaccard", "Option D"))
for i, lab in ((4, "Precision"), (5, "Recall"), (6, "F1")):
    print("  %-20s %12s %12s" % (lab, pct(res["Jaccard"][i]), pct(res["Option D"][i])))
opp = [c for c in scored if c["opportunity_relevant"]]
for name, key in (("Jaccard", "jaccard_decision"), ("Option D", "option_d_decision")):
    got = sum(1 for c in opp if c["scores"][key])
    res.setdefault("orec", {})[name] = (got, len(opp))
print("  %-20s %12s %12s" % ("Opportunity Recall",
                             pct(res["orec"]["Jaccard"][0] / len(opp)),
                             pct(res["orec"]["Option D"][0] / len(opp))))
print("  (Opportunity Recall sur n=%d cas porteurs d'un signal fort)" % len(opp))

print("\n=== 4. PAR SOUS-GROUPE (avec IC 95%% de Wilson) ===")
for fam in ("TP_SHORT", "TP_LONG", "TP_BURIED", "TN_LEXICAL", "TN_KITCHEN_SINK"):
    sub = [c for c in scored if c["family"] == fam]
    print("  %s (n=%d, %s)" % (fam, len(sub), "recall" if fam.startswith("TP") else "precision/FPR"))
    for name, key in (("Jaccard", "jaccard_decision"), ("Option D", "option_d_decision")):
        tp, tn, fp, fn = confusion(sub, key)
        if fam.startswith("TP"):
            print("      %-9s recall %6s %s" % (name, pct(tp / len(sub)), wilson(tp, len(sub))))
        else:
            print("      %-9s FPR    %6s %s  (FP=%d)"
                  % (name, pct(fp / len(sub)), wilson(fp, len(sub)), fp))

print("\n=== 5. MATRICE DE TRANSITION (n=%d) ===" % len(scored))
b = [c for c in scored if c["scores"]["jaccard_decision"] and not c["scores"]["option_d_decision"]]
cc = [c for c in scored if not c["scores"]["jaccard_decision"] and c["scores"]["option_d_decision"]]
both = [c for c in scored if c["scores"]["jaccard_decision"] and c["scores"]["option_d_decision"]]
none = [c for c in scored if not c["scores"]["jaccard_decision"] and not c["scores"]["option_d_decision"]]
print("  Jaccard PASS -> D PASS : %d" % len(both))
print("  Jaccard PASS -> D FAIL : %d   <- signaux potentiellement perdus" % len(b))
print("  Jaccard FAIL -> D PASS : %d   <- signaux recuperes" % len(cc))
print("  Jaccard FAIL -> D FAIL : %d" % len(none))
nb, nc = len(b), len(cc)
if nb + nc:
    pv = min(1.0, 2 * sum(math.comb(nb + nc, k) for k in range(min(nb, nc) + 1)) / 2 ** (nb + nc))
    print("  McNemar exact (apparie) : b=%d c=%d p=%.4g %s"
          % (nb, nc, pv, "significatif" if pv < 0.05 else "NON significatif"))
print("    dont vrais positifs perdus  : %d" % sum(1 for c in b if c["label"] == "relevant"))
print("    dont faux positifs elimines : %d" % sum(1 for c in b if c["label"] == "not_relevant"))
print("    dont vrais positifs gagnes  : %d" % sum(1 for c in cc if c["label"] == "relevant"))
print("    dont faux positifs ajoutes  : %d" % sum(1 for c in cc if c["label"] == "not_relevant"))

print("\n=== 6. CAS AMBIGUS (n=%d, hors metriques) ===" % len(amb))
for name, key in (("Jaccard", "jaccard_decision"), ("Option D", "option_d_decision")):
    print("  %-9s accepte %d/%d" % (name, sum(1 for c in amb if c["scores"][key]), len(amb)))

print("\n=== 7. MECANISME : Option D trouve-t-elle LA bonne phrase ? ===")
buried = [c for c in cases if c["family"] == "TP_BURIED" and c["scores"]["option_d_decision"]]
ok = sum(1 for c in buried if c["scores"]["gold_sentence_matched"])
print("  TP_BURIED acceptes : %d | phrase gold effectivement selectionnee : %d" % (len(buried), ok))

print("\n=== 8. CAS INSTRUCTIFS ===")
def show(title, items, n=3):
    print("  %s" % title)
    for c in items[:n]:
        s = c["scores"]
        print("    %s [%s] %s" % (c["id"], c["family"], c["source_title"][:52]))
        print("        gold=%s | doc=%dm | jaccard=%.4f(%d) -> %s | couverture=%.4f(%d) -> %s"
              % (c["label"], s["document_word_count"], s["jaccard_score"], s["jaccard_shared_words"],
                 s["jaccard_decision"], s["max_option_d_coverage"], s["option_d_shared_words"],
                 s["option_d_decision"]))
    if not items:
        print("    (aucun)")

show("Vrais positifs recuperes par Option D :", [c for c in cc if c["label"] == "relevant"])
show("Vrais positifs perdus par Option D :", [c for c in b if c["label"] == "relevant"])
show("Faux positifs de Jaccard :", [c for c in scored if c["label"] == "not_relevant" and c["scores"]["jaccard_decision"]])
show("Faux positifs d'Option D :", [c for c in scored if c["label"] == "not_relevant" and c["scores"]["option_d_decision"]])

(HERE / "results.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nresultats detailles : benchmark/results.json")
