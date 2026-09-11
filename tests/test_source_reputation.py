import pytest

from agents import source_reputation


@pytest.fixture(autouse=True)
def isolated_reputation_file(tmp_path, monkeypatch):
    monkeypatch.setattr(source_reputation, "REPUTATION_FILE", tmp_path / "source_reputation.json")


def _evidence(platform):
    return [{"platform": platform}]


def test_no_history_means_no_adjustment():
    assert source_reputation.load_reputation() == {}
    assert source_reputation.effective_quality("reddit") == source_reputation.base_quality("reddit")


def test_validate_increases_effective_quality():
    base = source_reputation.base_quality("blog")
    source_reputation.update_from_decision(_evidence("blog"), "validate")
    assert source_reputation.effective_quality("blog") > base


def test_reject_decreases_effective_quality():
    base = source_reputation.base_quality("press_release")
    source_reputation.update_from_decision(_evidence("press_release"), "reject")
    assert source_reputation.effective_quality("press_release") < base


def test_investigate_is_a_weaker_positive_than_validate():
    source_reputation.update_from_decision(_evidence("forum"), "investigate")
    after_investigate = source_reputation.effective_quality("forum")

    source_reputation.update_from_decision(_evidence("github"), "validate")
    after_validate = source_reputation.effective_quality("github")

    base = source_reputation.base_quality("forum")
    assert 0 < (after_investigate - base) < (after_validate - source_reputation.base_quality("github"))


def test_adjustment_is_bounded_even_after_many_validations():
    # MAX_ADJUSTMENT / LEARNING_RATE = 10 net validations reaches the cap;
    # a few times that is enough to prove it holds without a slow loop.
    repeats = int(source_reputation.MAX_ADJUSTMENT / source_reputation.LEARNING_RATE) * 3
    for _ in range(repeats):
        source_reputation.update_from_decision(_evidence("reddit"), "validate")
    quality = source_reputation.effective_quality("reddit")
    assert quality <= 1.0
    entry = source_reputation.load_reputation()["reddit"]
    assert entry["adjustment"] <= source_reputation.MAX_ADJUSTMENT


def test_adjustment_never_pushes_quality_below_floor():
    repeats = int(source_reputation.MAX_ADJUSTMENT / source_reputation.LEARNING_RATE) * 3
    for _ in range(repeats):
        source_reputation.update_from_decision(_evidence("reddit"), "reject")
    assert source_reputation.effective_quality("reddit") >= 0.05


def test_unknown_action_is_a_no_op():
    before = source_reputation.load_reputation()
    result = source_reputation.update_from_decision(_evidence("reddit"), "archive")
    assert result == before


def test_decision_updates_every_platform_behind_the_evidence():
    evidence = [{"platform": "reddit"}, {"platform": "github"}]
    source_reputation.update_from_decision(evidence, "validate")
    reputation = source_reputation.load_reputation()
    assert "reddit" in reputation and "github" in reputation
    assert reputation["reddit"]["validated"] == 1
    assert reputation["github"]["validated"] == 1


def test_history_counts_accumulate_and_net_out():
    source_reputation.update_from_decision(_evidence("reddit"), "validate")
    source_reputation.update_from_decision(_evidence("reddit"), "validate")
    source_reputation.update_from_decision(_evidence("reddit"), "reject")
    entry = source_reputation.load_reputation()["reddit"]
    assert entry == {
        "validated": 2, "rejected": 1, "investigated": 0,
        "adjustment": round((2 - 1) * source_reputation.LEARNING_RATE, 3),
    }


def test_apply_reputation_overrides_source_quality_without_mutating_input():
    source_reputation.update_from_decision(_evidence("reddit"), "reject")
    original = [{"platform": "reddit", "source_quality": 0.9}]
    adjusted = source_reputation.apply_reputation(original)

    assert adjusted[0]["source_quality"] == source_reputation.effective_quality("reddit")
    assert original[0]["source_quality"] == 0.9  # untouched
