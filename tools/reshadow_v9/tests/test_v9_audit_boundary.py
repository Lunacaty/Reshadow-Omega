"""V9 audit boundary cases. No gradient updates, live services or human trajectories."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools.reshadow_v9 import train_v9 as train
from tools.reshadow_v9.scheduler import summarize_four_cell, linear_score_bounds


def test_empty_denominators():
    w = SimpleNamespace(finished=[dict(parent_id=0, arm_role=5, score=float("nan"))],
                        cost={"openings_sha256":"a"*64, "dependency_by_parent":["opening"]}, elapsed_sec=.001)
    with patch.object(train, "run_v9_wave", return_value=(w, None)):
        match = train.evaluate_zero_search_match([], Path("."), None, None, "cpu", "train", 1, 1, 1, 1)
        curve = train.evaluate_exit_curve([], Path("."), None, None, "cpu", [1], 1, 1, 1, 1, 0)
    assert not match["games"] and match["unknown"] == match["scheduled"] == 1
    assert match["mean_score"] is match["delta_vs_50_ci95"] is None
    assert match["score_bounds"] == [0., 1.]
    assert curve["j_means"] == {"0":None, "1":None, "inf":None}
    assert all(row["signed_diff"] is None for row in curve["intervals"])
    assert curve["scheduled_weights"] == [1.]  # exploration fallback, not a measured tie
    assert curve["paired_vs_k0"]["inf"]["bounds"] == [-1., 1.]
    assert curve["paired_vs_k0"]["inf"]["ci95"] is None
    assert not curve["paired_vs_k0"]["inf"]["n_paired"]
    assert curve["dependencies"]["opening"]["intervals"][0]["signed_diff"] is None
    json.dumps([match, curve], allow_nan=False)


def test_partial_pairs():
    def wave(scores):
        rows = [dict(parent_id=i, arm_role=1, score=x) for i,x in enumerate(scores)]
        return SimpleNamespace(finished=rows, cost={"openings_sha256":"b"*64, "dependency_by_parent":["opening"]*2},elapsed_sec=0.), None
    # Only one paired parent: teacher won there (+1), but the remaining baseline is a known win.
    with patch.object(train, "run_v9_wave", side_effect=[wave([0,1]),wave([1,float("nan")])]):
        c = train.evaluate_exit_curve([], Path("."), None, None, "cpu", [1], 2, 1, 1, 1, 0,
                                     include_full_teacher=False)
    p = c["paired_vs_k0"]["1"]
    assert p["n_paired"] == 1 and p["mean_diff"] == 1 and p["bounds"] == [0., .5]
    assert c["j_bounds"]["1"] == [.5, 1.]
    shifted = wave([0,1])
    shifted[0].cost["openings_sha256"]="c"*64
    with patch.object(train,"run_v9_wave",side_effect=[wave([0,1]),shifted]):
        try:
            train.evaluate_exit_curve([],Path("."),None,None,"cpu",[1],2,1,1,1,0,include_full_teacher=False)
        except ValueError as exc:
            assert "deals" in str(exc)
        else:
            raise AssertionError("accepted equal strata with unequal deals")


def test_no_inherited_trigger():
    early = dict(parent_id=0, arm_role=0, score=1.)
    info = summarize_four_cell([early])
    assert info["n_total"] == info["n_early_terminated"] == info["n_population_resolved"] == 1
    assert info["n_complete"] == 0 and info["full_pop_A_mean"] == 1.
    assert info["A_mean"] is info["B_minus_A"] is info["downstream_gap_detected"] is None
    assert info["full_pop_bounds"]["B_minus_A"] == [0.,0.]
    stopped = summarize_four_cell([dict(early, score=float("nan"))])
    assert stopped["n_early_terminated"] == 0 and stopped["n_unresolved"] == 1
    assert stopped["full_pop_bounds"]["B_minus_A"] == [-1.,1.]
    assert stopped["full_pop_bounds"]["interaction"] == [-2.,2.]
    # One unknown arm; the other three arms bound the full-population interaction.
    rows = [dict(parent_id=1,arm_role=r,score=v) for r,v in [(1,1.),(2,0.),(3,0.),(4,float("nan"))]]
    stats = summarize_four_cell([early]+rows)
    assert stats["n_unresolved"] == 1 and stats["B_minus_A"] is None
    assert stats["full_pop_bounds"]["B_minus_A"] == [.5,.5]
    assert stats["full_pop_bounds"]["interaction"] == [-.5,0.]
    assert linear_score_bounds({1:1., 2:0., 7:1., 8:None}, {1:1,2:-1,7:-1,8:1}) == (0., 1.)
    alias = [dict(parent_id=4,arm_role=r,score=float("nan")) for r in (2,3)]
    alias += [dict(alias[0],arm_role=1,alias_of=2), dict(alias[1],arm_role=4,alias_of=3)]
    bounds = summarize_four_cell(alias)["full_pop_bounds"]
    assert bounds["A"] == [0.,1.] and bounds["interaction"] == [0.,0.]
    assert summarize_four_cell([])["A_mean"] is None
    json.dumps([stats, info], allow_nan=False)


def verify_boundary_receipts(path):
    """Read the two real --v9-wave outputs from this regression, without playing them again."""
    root = Path(path)
    for cap, total, closed in ((105,104,0),(106,106,1)):
        folder = root / "post" / f"natural-{cap}"
        def read(name):
            return json.loads((folder/name).read_text(encoding="utf-8-sig"))
        acc, iso, models = map(read, ("wave_accounting.json","isolated_arms.json","models.json"))
        assert acc["stop_reason"] == "network_rows" and acc["network_rows"] == total <= cap
        assert acc["complete_prefix"] == len(iso["rows"]) == models["accepted_parent_prefix"] == closed
        assert acc["emitted_roles"] == [1<<5] * closed
        if closed:
            baseline = json.loads((root / "pre/natural-215119-0/isolated_arms.json").read_text(encoding="utf-8-sig"))
            assert iso["rows"][0] == next(r for r in baseline["rows"] if r["parent"] == 0)


def test_resume_contract(directory=None):
    """CPU-only synthetic optimizer slots, no training, no update, no game data."""
    from tempfile import TemporaryDirectory
    import torch
    from tools.reshadow_v9.model import ReshadowV9Model, V9ModelConfig
    from tools.reshadow_v9.paired_evidence import weights_sha256
    cfg = V9ModelConfig(rule_dim=16, state_dim=16, state_layers=1, rule_layers=1,
                        dropout=0., rule_format="tree-v1")
    with TemporaryDirectory(dir=directory, prefix="untrained-test-") as tmp:
        a, b = ReshadowV9Model(cfg).eval(), ReshadowV9Model(cfg).eval()
        opt_a = torch.optim.AdamW(a.parameters(), lr=.001)
        opt_b = torch.optim.AdamW(b.parameters(), lr=.002)
        # A test fixture, not an optimization: deliberately allocate just one live slot.
        pa = next(a.parameters())
        opt_a.state[pa] = dict(step=torch.tensor(3.), exp_avg=torch.full_like(pa,.125),
                               exp_avg_sq=torch.full_like(pa,.5))
        root = Path(tmp)
        path = root / "mock.pt"
        before = weights_sha256(b)
        def rejected(f, reason):
            try:
                f()
            except ValueError as exc:
                assert reason in str(exc), exc
                assert weights_sha256(b) == before and not opt_b.state
            else:
                raise AssertionError("accepted bad checkpoint: " + reason)

        weights = root / "weights_only.pt"
        train._save_checkpoint(weights, a, None, {})
        rejected(lambda: train.load_checkpoint(weights, "cpu", b, opt_b), "optimizer state missing")
        assert weights_sha256(train.load_checkpoint(weights, "cpu")[0]) == weights_sha256(a)

        keys = dict(group="C", generation=2, parent="p", campaign="s")
        rec = dict(group="C", generation=2, parent_sha256="p", campaign_sha256="s",
                   train=dict(steps=3), eval_vs_s0=dict(delta_vs_50_ci95=(.1, .2)))
        train._commit_generation(path, a, opt_a, rec)
        rejected(lambda: train.load_checkpoint(path, "cpu", b, opt_a), "not bound")
        def resume(**changes):
            return train._resume_generation(path, "cpu", b, opt_b, **dict(keys, **changes))
        for k, v in (("group","A"),("generation",1),("parent","x"),("campaign","t")):
            rejected(lambda: resume(**{k:v}), "next generation")
        summary = root / "summary.json"
        train._save_json(summary, dict(rec, checkpoint_sha256="0"*64))
        rejected(resume, "digest")
        train._save_json(summary, dict(rec, train=dict(steps=4)))
        rejected(resume, "disagree")
        train._save_json(summary, rec)
        result = resume()
        assert result == json.loads(summary.read_text(encoding="utf-8"))
        assert weights_sha256(a) == weights_sha256(b)
        pb = next(b.parameters())
        assert opt_b.param_groups[0]["lr"] == .001
        assert all(torch.equal(v,opt_b.state[pb][k]) for k,v in opt_a.state[pa].items())


if __name__ == "__main__":
    import sys
    test_empty_denominators()
    test_partial_pairs()
    test_no_inherited_trigger()
    test_resume_contract(sys.argv[1] if len(sys.argv)>1 else None)
    print("Empty, incomplete, aliases and synthetic checkpoint resume: PASS")
    if len(sys.argv) > 1:
        verify_boundary_receipts(sys.argv[1])
        print("Budget boundary, preserved natural result: PASS")
