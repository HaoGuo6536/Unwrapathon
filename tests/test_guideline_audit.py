"""The registered change-18b selection rule and its one-time receipt."""

import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "guideline_audit", Path(__file__).resolve().parents[1] / "scripts/guideline_audit.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def row(guideline, f1, kappa, eligible=True):
    return (Path(f"summary_{guideline}.json"),
            {"guideline": guideline, "selection": {"mean_pairwise_f1": f1, "mean_multi_point_kappa": kappa,
                                                   "eligible": eligible}})


def test_rank_drops_ineligible_then_orders_by_f1():
    ranked = audit.rank([row("v2-aspect", 0.9, 0.5, eligible=False), row("v2-claim", 0.6, 0.4)])
    assert [r[1]["guideline"] for r in ranked] == ["v2-claim"]
    ranked = audit.rank([row("v2-aspect", 0.70, 0.5), row("v2-claim", 0.72, 0.1)])
    assert ranked[0][1]["guideline"] == "v2-claim"


def test_rank_ties_break_on_kappa_then_registered_order():
    ranked = audit.rank([row("v2-aspect", 0.7, None), row("v2-claim", 0.7, 0.2)])
    assert ranked[0][1]["guideline"] == "v2-claim"  # Undefined kappa ranks last.
    ranked = audit.rank([row("v2-claim", 0.7, 0.2), row("v2-aspect", 0.7, 0.2)])
    assert ranked[0][1]["guideline"] == "v2-aspect"


def test_select_writes_null_receipt_once(tmp_path):
    found = {}
    for guideline in audit.CANDIDATES:
        path = tmp_path / f"summary_{guideline}.json"
        path.write_text("{}", encoding="utf-8")
        found[("train", 42, guideline)] = (path, row(guideline, 0.8, 0.5, eligible=False)[1])
    receipt = audit.select(found, cache=tmp_path)
    assert receipt["selected"] is None
    assert json.loads((tmp_path / "guideline_selection.json").read_text(encoding="utf-8"))["selected"] is None
    with pytest.raises(FileExistsError):
        audit.select(found, cache=tmp_path)
