"""Test isolation: the suite must never write into the repository's real data.

Several tests call ``run_pipeline.run()``, which writes memory/*.json. Before
this fixture existed, every full test run rewrote memory/evidence_quality.json
and memory/opportunities.json in the working tree (FRESHNESS decays with the
wall clock, so the content changed each time).

The fixture is session-scoped so that it is active before the module-scoped
``ensure_pipeline_has_run`` fixtures. All tests share one temporary copy of
memory/, which preserves the previous "shared memory directory" semantics
without touching the repository. Tests that monkeypatch these paths
themselves still override it for their own duration.
"""

import hashlib
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REAL_MEMORY = ROOT / "memory"
# Real data directories the suite may read but must never modify.
GUARDED_DIRS = (REAL_MEMORY, ROOT / "opportunity_data")


def _snapshot(dirs) -> dict:
    digest = {}
    for base in dirs:
        if not base.exists():
            continue
        for path in sorted(p for p in base.rglob("*") if p.is_file()):
            digest[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest


@pytest.fixture(scope="session", autouse=True)
def isolated_memory(tmp_path_factory):
    before = _snapshot(GUARDED_DIRS)

    memory = tmp_path_factory.mktemp("memory")
    if REAL_MEMORY.exists():
        shutil.copytree(REAL_MEMORY, memory, dirs_exist_ok=True)

    import run_collectors
    import run_pipeline
    from agents import evidence_update, source_reputation
    from api import store

    mp = pytest.MonkeyPatch()
    mp.setattr(run_pipeline, "MEMORY", memory)
    mp.setattr(run_collectors, "MEMORY", memory)
    mp.setattr(run_collectors, "COLLECTED_FILE", memory / "collected_articles.json")
    mp.setattr(store, "MEMORY", memory)
    mp.setattr(store, "OPPORTUNITIES_FILE", memory / "opportunities.json")
    mp.setattr(store, "EVIDENCE_FILE", memory / "evidence.json")
    mp.setattr(store, "DECISIONS_FILE", memory / "decisions.json")
    mp.setattr(evidence_update, "KNOWLEDGE_STATE_FILE", memory / "knowledge_state.json")
    mp.setattr(source_reputation, "REPUTATION_FILE", memory / "source_reputation.json")
    try:
        yield memory
    finally:
        mp.undo()

    after = _snapshot(GUARDED_DIRS)
    changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    if changed:
        pytest.fail(
            "The test suite modified real data files (tests must use tmp_path): "
            + ", ".join(changed),
            pytrace=False,
        )


@pytest.fixture(autouse=True)
def test_author_salt(monkeypatch):
    """Tests never use the real AUTHOR_HASH_SALT loaded from .env.

    The GitHub adapter loads .env at import and refuses to hash without a salt.
    A fixed, non-secret test salt keeps tests deterministic and keeps the real
    secret out of test behaviour. Tests that need it absent delete it themselves.
    """
    monkeypatch.setenv("AUTHOR_HASH_SALT", "test-salt-not-secret")
