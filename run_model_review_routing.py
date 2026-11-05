"""Validate a source-bound model-review bundle and build deterministic routing overlay."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from cognitive_kernel import CognitiveKernel
from opportunity_engine.model_review import load_review_bundle
from opportunity_engine.review_routing import build_routing_overlay


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-dir',type=Path,default=Path('first_real_discovery_runs/20260911T172216Z'))
    p.add_argument('--review',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(argv)
    triage=json.loads((a.run_dir/'candidate_triage/candidate_triage.json').read_text(encoding='utf-8'))
    kernel=CognitiveKernel(a.run_dir/'kernel-journal.json')
    allowed={c['candidate_id'] for c in triage['canonical_candidates']}
    review=load_review_bundle(a.review,kernel=kernel,allowed_candidate_ids=allowed)
    overlay=build_routing_overlay(triage,review)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    if a.output.exists():
        raise SystemExit('refusing to overwrite routing overlay')
    a.output.write_text(json.dumps(overlay,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps(overlay['counts'],sort_keys=True))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
