"""Post-rule fixtures do not score any experiment seed."""

import hashlib
from itertools import product

import numpy as np
import pytest
from numpy.testing import assert_allclose, assert_array_equal

from unwrapathon.temporal.drift_rule import (
    LEGACY_RULE,
    DriftRule,
    apply_rule,
    block_evidence,
    evidence_arrays,
)
from unwrapathon.temporal.drift_synthetic import make_panel, make_small_n_panel
from unwrapathon.temporal.vector_gate import (
    initial_params,
    run_vector_gate,
    shifting_flags,
)


def test_old_panel_pin_and_optional_capture_do_not_consume_randomness():
    bank = np.random.default_rng(42).normal(size=(8, 5, 4, 6))
    original = make_panel(bank, 43, K=10)
    digest = hashlib.sha256()
    for key, value in sorted(original.items()):
        digest.update(key.encode())
        digest.update(value.tobytes())
    assert digest.hexdigest() == "1eb87b233b8e4afd4fa93a55123cd6315b1ede6c6b529c870e9708cfaa1bddf0"
    blocks = {}
    captured = make_panel(bank, 43, K=10, blocks=blocks)
    for key in original:
        assert_array_equal(original[key], captured[key])
    for (i, t), rows in blocks.items():
        assert len(rows) == original["n"][i, t]
        if original["defined"][i, t]:
            mean = rows.mean(axis=0)
            assert_allclose(mean / np.linalg.norm(mean), original["raw"][i, t], atol=1e-7)


def test_small_n_types_deterministic_paired_and_separate():
    bank = np.random.default_rng(42).normal(size=(8, 5, 4, 6))
    blocks, again = {}, {}
    panel = make_small_n_panel(bank, 43, pairs=3, blocks=blocks)
    other = make_small_n_panel(bank, 43, pairs=3, blocks=again)
    for key in panel:
        assert_array_equal(panel[key], other[key])
    for key, value in blocks.items():
        assert_array_equal(value, again[key])
    assert panel["n"].min() >= 5 and panel["n"].max() <= 9
    for i in range(0, 6, 2):
        assert_array_equal(panel["n"][i], panel["n"][i + 1])
        onset, end = panel["starts"][i], panel["ends"][i]
        assert_array_equal(panel["raw"][i, :onset], panel["raw"][i + 1, :onset])
        assert not panel["labels"][i].any()
        assert panel["labels"][i + 1, onset:end + 3].all()
        assert panel["labels"][i + 1].sum() == end + 3 - onset
        assert (panel["mixture"][i, onset:end + 1] <= .5).all()
        assert (panel["mixture"][i + 1, onset:] >= .8).all()
        assert not panel["mixture"][i, end + 1:].any()


def test_leave_one_out_rejects_one_outlier_and_keeps_shared_shift():
    centre, previous = np.array([.1, .1]), np.array([.9, -.1])
    contaminated = np.array([[1., 0.]] * 4 + [[0., 1.]])
    shared = np.array([[0., 1.]] * 5)
    bad, good = (block_evidence(rows, centre, previous) for rows in (contaminated, shared))
    assert bad["min_delta"] < .1 and bad["support_share"] < .5
    assert good["min_delta"] > .1 and good["support_share"] == 1
    for rows, evidence in ((contaminated, bad), (shared, good)):
        for j in range(len(rows)):
            total = np.delete(rows, j, axis=0).sum(axis=0)
            without = total / np.linalg.norm(total) - centre
            cosine = np.dot(without, previous) / (np.linalg.norm(without) * np.linalg.norm(previous))
            assert evidence["loo_delta"][j] == pytest.approx(1 - cosine)
    # No block can vote itself into the reference. The outlier has no support.
    assert bad["loo_support"][-1] <= 0


@pytest.mark.parametrize("loo,support,min_n,persistence", list(product(
    (False, True), (0., .5), (5, 8, 10), (2, 3))))
def test_each_candidate_qualifies_then_persists(loo, support, min_n, persistence):
    rule = DriftRule(min_n, persistence, loo, support)
    out = {"p": np.full((2, 4), .9), "defined": np.ones((2, 4), bool)}
    evidence = {"min_delta": np.array([[0.] * 4, [1.] * 4]),
                "support_share": np.array([[0.] * 4, [1.] * 4])}
    n = np.array([[5] * 4, [min_n] * 4])
    flags = apply_rule(out, n, rule, theta=.1, evidence=evidence, burn_in=0)
    assert flags[1].tolist() == [t >= persistence - 1 for t in range(4)]
    if loo or support or min_n > 5:
        assert not flags[0].any()
    else:
        # Persistence alone cannot reject sustained contamination at sufficient n.
        assert flags[0].tolist() == [t >= persistence - 1 for t in range(4)]


def test_legacy_identity_gaps_and_rejected_defined_reset():
    p = np.array([[.5, np.nan, .7, .9, .9, .9]])
    defined = np.isfinite(p)
    out = {"p": p, "defined": defined}
    n = np.array([[8, 0, 8, 5, 8, 8]])
    assert_array_equal(apply_rule(out, n, LEGACY_RULE, theta=.1, burn_in=0),
                       shifting_flags(p, defined, burn_in=0))
    assert_array_equal(apply_rule(out, n, DriftRule(min_n=8), theta=.1, burn_in=0),
                       [[False, False, True, False, False, True]])
    assert_array_equal(apply_rule(out, n, DriftRule(persistence=3), theta=.1, burn_in=0),
                       [[False, False, False, True, True, True]])


def test_post_rule_prefix_causal_subset_and_gate_unchanged():
    bank = np.random.default_rng(42).normal(size=(8, 5, 4, 6))
    blocks = {}
    panel = make_small_n_panel(bank, 43, pairs=3, blocks=blocks)
    out = run_vector_gate(panel["c"], panel["n"], panel["N"], initial_params(6))
    original = {key: value.copy() for key, value in out.items() if isinstance(value, np.ndarray)}
    evidence = evidence_arrays(blocks, panel["centre"], out)
    rule = DriftRule(loo_delta=True, support_share=.5)
    flags = apply_rule(out, panel["n"], rule, theta=.5, evidence=evidence)
    prefix = apply_rule({key: value[:, :40] for key, value in original.items()},
                        panel["n"][:, :40], rule, theta=.5,
                        evidence={key: value[:, :40] for key, value in evidence.items()})
    assert_array_equal(prefix, flags[:, :40])
    assert not (flags & ~out["shifting"]).any()
    for key, value in original.items():
        assert_array_equal(out[key], value)


def test_rule_invalid_and_missing_evidence_fail_closed():
    for kwargs in ({"min_n": 4}, {"persistence": 1}, {"support_share": np.nan}):
        with pytest.raises(ValueError):
            DriftRule(**kwargs)
    out = {"p": np.ones((1, 3)), "defined": np.ones((1, 3), bool)}
    with pytest.raises(ValueError, match="evidence"):
        apply_rule(out, np.full((1, 3), 5), DriftRule(loo_delta=True), theta=.1)
    zero = block_evidence(np.zeros((5, 2)), np.zeros(2), np.zeros(2))
    assert not zero["valid"] and np.isnan(zero["min_delta"])
