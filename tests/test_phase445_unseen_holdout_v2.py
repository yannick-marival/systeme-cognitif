from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from opportunity_engine.demand_boundary import build_boundary_request
from opportunity_engine.demand_boundary_openai import (
    DemandBoundaryOpenAIConfig,
    build_demand_boundary_openai_payload,
    provider_visible_input,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/semantic_provider/phase445_unseen_holdout_v2.json"
EXPECTED_SHA = "9f4de3c9773e50dcebb8f7e77c977145dd63da255c7f8887419ca8128bbeaf66"

KNOWN_FIXTURES = [
    ROOT / "tests/fixtures/semantic_provider/phase442_explicit_demand_boundary.json",
    ROOT / "tests/fixtures/semantic_provider/phase443_unseen_holdout.json",
    ROOT / "tests/fixtures/semantic_provider/phase444e_attribution_regression.json",
]


def _load():
    raw = FIXTURE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
    return json.loads(raw.decode("utf-8"))


def _tokens(text):
    return set(re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+", text.lower()))


def _jaccard(a, b):
    aa, bb = _tokens(a), _tokens(b)
    return len(aa & bb) / max(1, len(aa | bb))


def _known_texts():
    out = []
    for path in KNOWN_FIXTURES:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for case in payload.get("cases", []):
            text = case.get("text")
            if isinstance(text, str):
                out.append(text)
    return out


def test_holdout_identity_balance_and_domains():
    d = _load()
    assert d["suite_version"] == "PHASE4_4_5_UNSEEN_HOLDOUT_V2"
    assert d["scientific_role"] == "FRESH_UNSEEN_HOLDOUT"
    assert d["generalization_test"] is True
    cases = d["cases"]
    assert len(cases) == 40
    assert sum(c["expected_decision"] == "PROPOSAL" for c in cases) == 20
    assert sum(c["expected_decision"] == "NO_PROPOSAL" for c in cases) == 20
    assert len({c["domain"] for c in cases}) == 10
    for domain in {c["domain"] for c in cases}:
        rows = [c for c in cases if c["domain"] == domain]
        assert len(rows) == 4
        assert sum(c["expected_decision"] == "PROPOSAL" for c in rows) == 2
        assert sum(c["expected_decision"] == "NO_PROPOSAL" for c in rows) == 2


def test_holdout_is_not_exact_or_near_duplicate_of_known_fixtures():
    new = [c["text"] for c in _load()["cases"]]
    old = _known_texts()
    assert not (set(new) & set(old))
    worst = 0.0
    worst_pair = None
    for n in new:
        for o in old:
            score = _jaccard(n, o)
            if score > worst:
                worst = score
                worst_pair = (n, o)
    assert worst < 0.72, (worst, worst_pair)


def test_holdout_has_no_internal_near_duplicates():
    cases = _load()["cases"]
    for i, a in enumerate(cases):
        for b in cases[i+1:]:
            assert _jaccard(a["text"], b["text"]) < 0.72, (a["case_id"], b["case_id"])


def test_expected_labels_and_metadata_are_not_provider_visible():
    for case in _load()["cases"]:
        req = build_boundary_request(
            observation_id=case["case_id"],
            source_record_id=f"holdout-v2:{case['case_id']}",
            source_type=case["source_type"],
            source_timestamp=None,
            observation_text=case["text"],
        )
        payload = build_demand_boundary_openai_payload(
            req,
            DemandBoundaryOpenAIConfig(model="gpt-5.6-luna"),
        )
        visible = provider_visible_input(payload)
        raw = json.dumps(visible, ensure_ascii=False, sort_keys=True)
        assert "expected_decision" not in raw
        assert "expected_abstention_reason" not in raw
        assert case["case_id"] not in raw
        assert case["domain"] not in raw
        assert "allowed_components" not in raw
        assert "allowed_relations" not in raw


def test_surface_controls_are_predefined_and_balanced():
    cases = _load()["cases"]
    controls = [c for c in cases if "expected_abstention_reason" in c]
    assert len(controls) == 6
    counts = {}
    for c in controls:
        reason = c["expected_abstention_reason"]
        counts[reason] = counts.get(reason, 0) + 1
        assert c["expected_decision"] == "NO_PROPOSAL"
    assert counts == {
        "METRIC_ONLY": 2,
        "LISTING_ONLY": 2,
        "PROMOTIONAL": 2,
    }
