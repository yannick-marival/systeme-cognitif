import json

import run_pipeline
from run_pipeline import run


def test_pipeline_runs_end_to_end_on_the_20_articles():
    opportunities = run()
    assert isinstance(opportunities, list)

    articles = json.loads((run_pipeline.MEMORY / "articles.json").read_text(encoding="utf-8"))
    assert len(articles) == 20

    # Every produced opportunity must be traceable and explainable.
    for opp in opportunities:
        assert opp["status"] in {
            "BRUIT", "SIGNAL", "A_SURVEILLER", "INTERESSANTE",
            "CORROBOREE", "OPPORTUNITE_FORTE", "A_INVESTIGUER", "REJETEE",
        }
        assert opp["sources"], "an opportunity must always point back to its sources"

    for path in ("evidence.json", "evidence_quality.json", "opportunities.json"):
        assert (run_pipeline.MEMORY / path).exists()


def test_zero_retained_opportunities_is_a_valid_outcome():
    # The system must be able to say "nothing here" -- it should never be
    # forced to invent an opportunity just because articles were scored.
    opportunities = run()
    retained = [o for o in opportunities if o["status"] not in ("A_SURVEILLER", "BRUIT", "REJETEE")]
    assert isinstance(retained, list)  # 0 is fine, this must not raise or fake a result
