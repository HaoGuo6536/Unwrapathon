"""Fresh-membership E7 checks for the explicit R15 post-processing policy."""

import pytest
from test_groups import Vectors
from test_measure_e7 import load_script
from test_run_artifact import make_dataset

from unwrapathon.contracts import Theme
from unwrapathon.io import read_jsonl, write_jsonl_atomic
from unwrapathon.themes.groups import OWNER_GROUP_OVERRIDES, ThemeGroup, group_id_for


def groups(memberships):
    return [ThemeGroup(group_id=group_id_for(ids), theme_ids=ids) for ids in memberships]


def test_offline_synthetic_scores_fresh_partition_and_rejects_missing_truth():
    script = load_script()
    truth = {f"{topic}_{style}": {"topic": topic} for topic in range(8) for style in range(3)}
    pure = [[f"{topic}_{style}" for style in range(3)] for topic in range(8)]
    assert script.score_memberships(groups(pure), truth) == {
        "status": "PASS", "recovered": 8, "total_topics": 8, "mixed_groups": []}
    mixed = pure[2:] + [pure[0] + pure[1]]
    result = script.score_memberships(groups(mixed), truth)
    assert result["status"] == "FAIL" and result["mixed_groups"]
    with pytest.raises(ValueError, match="partition"):
        script.score_memberships(groups(pure[:-1]), truth)


def test_real_measurement_applies_override_and_records_distinct_counts(monkeypatch, tmp_path):
    directory = make_dataset(tmp_path / "data", monkeypatch)
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    write_jsonl_atomic(directory / "groups.jsonl", groups([[t.theme_id] for t in themes if t.parent_theme_id is None]))
    monkeypatch.setitem(OWNER_GROUP_OVERRIDES, "fixture", {
        "decision": "fixture decision", "split": [], "merge": [["verified", "partial"]]})
    result = load_script().measure_real(directory, tmp_path / "out", embedder=Vectors([[0, 1], [0, -1]]))
    assert result["owner_override"]["changed"] and result["api_calls"] == 0
    merged = next(g for g in result["after"] if len(g["members"]) == 2)
    assert merged["countable_records"] == 5
    assert merged["records"] < sum(m["records"] for m in merged["members"])
    assert merged["label"] is None and merged["verdict"] is None


def test_r15_scoring_requires_all_founding_ids():
    with pytest.raises(ValueError, match="R15 evaluation missing theme IDs"):
        load_script().score_owner_granularity(groups([["unknown"]]))


@pytest.mark.parametrize("option", ["--truth", "--no-owner-overrides"])
def test_new_measurement_options_require_read_only_mode(option, tmp_path):
    args = [option, str(tmp_path / "truth.json")] if option == "--truth" else [option]
    with pytest.raises(SystemExit) as error:
        load_script().main(args)
    assert error.value.code == 2
