"""Only the cloud-continuity patch: synthetic messages and mocked engine, no games or learning."""
import sys
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from tools.reshadow_v9 import train_v9 as trainer
from tools.reshadow_v9 import wave_client as wave
from tools.reshadow_v9.paired_evidence import FIELDS, WaveEvidence


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("expected a refusal")


def check_entropy():
    m = np.zeros((7, 16), dtype=np.int32)
    m[:, 2], m[:, 8] = [7, 2, 1, 2, 12, 8, 9], [1, 5, 2, 3, 2296, 1, 4]
    m[2, 4] = 1
    x = np.random.default_rng(413).normal(size=(len(m), 2296)).astype(np.float32)
    x[1, 5:] = np.nan
    x[6, 0] = 1e3
    sums, counts, ref = {}, {}, {}
    wave._accumulate_cell_entropy(m, x, sums, counts)
    for row, logits in zip(m, x):
        if row[4] != row[13] or row[8] <= 1:
            continue
        legal = logits[:row[8]].astype(np.float64)
        p = np.exp(np.clip(legal - legal.max(), -40., 0.))
        p /= p.sum()
        ref.setdefault(row[2], []).append(np.exp(-np.sum(p * np.log(np.clip(p, 1e-12, 1.)))))
    assert counts == {2: 2, 12: 1, 9: 1}
    for k, values in ref.items():
        np.testing.assert_allclose(sums[k], sum(values), rtol=1e-12)


def check_replay(root):
    folder = root / "replay"
    (folder/"wave").mkdir(parents=True)
    log = WaveEvidence(folder / "wave", "handoff", False)
    spec = wave.V9FeatureSpec()
    samples = []
    for i, n in enumerate([2, 4]):
        z = lambda *size: np.zeros(size, dtype=np.float32)
        ids = lambda size: np.full(size, -1, dtype=np.int32)
        data = (z(spec.global_dim), z(1, spec.entity_dim), ids(1),
                z(i, spec.event_dim), ids(i), ids(i), z(n, spec.legal_dim),
                ids(n), ids(n), ids(n), ids(n), np.zeros(n+1, np.int32), ids(0))
        row = log.observe(0, 0, 3, 0, 1, 2, bool(i), 0, -1, 1, data)
        samples.append(wave.HandoffSample(parent_id=0, version=5, k=2, arm_role=0, seat=0,
                    turn=3, a=1, b=0, is_handoff=bool(i), is_natural_student=not i,
                    old_logits=np.arange(n,dtype=np.float32), visible_row=row, za=0., zb=1.,
                    event_target=np.ones(spec.event_target_dim, np.float32) if i else None, **dict(zip(FIELDS, data))))
    log.close()
    samples.reverse()  # indexed training order need not match observation order
    wave.save_three_part_records(folder / "records", samples, [], resumable_replay=True)
    rec = dict(generation=5, samples=2, replay_sha256=trainer._replay_hashes(folder),
               wave_accounting=dict(complete_prefix=1))
    restored = trainer._restore_replay(folder, rec)
    for new, old in zip(restored, samples):
        assert new.parent_id == 5_000_000
        for field in vars(old):
            if field != "parent_id":
                np.testing.assert_equal(getattr(new, field), getattr(old, field))
    reject(lambda: trainer._restore_replay(folder, dict(rec, replay_sha256={"bad": 1})))


def check_recipe(root):
    prev = [1/272] * 272
    inp = {"cell_weights_272": [x/sum(range(1,273)) for x in range(1,273)]}
    nxt = trainer._next_cell_weights(prev, inp)
    saved = dict(exit_curve=inp, next_cell_weights=nxt)
    restored = trainer._resume_cell_weights(prev, saved)
    assert trainer._cell_command(nxt) == trainer._cell_command(restored) != trainer._cell_command(prev)
    reject(lambda: trainer._resume_cell_weights(prev, dict(saved, next_cell_weights=prev)))
    reject(lambda: trainer._teacher_recipe("compare72", True, 256, 2, .14))
    reject(lambda: trainer._teacher_recipe("train_c", False, 256, 2, float("nan")))
    # Real CLI routing with a synthetic completed generation: no engine, model or optimizer work.
    stub = root / "mock"
    stub.mkdir()
    initial = root / "anchor.fixture"
    initial.write_bytes(b"fixture only")
    argv = ["test", "--out", str(stub), "--device", "cpu", "--decksearch-cmd", "mock-engine",
            "--phase", "train_c", "--init-checkpoint", str(initial), "--s0-source", "selfplay-only",
            "--dynamic-cell-weights", "--max-turn-span", "2", "--tactical-margin", "0.14",
            "--generations", "1", "--solver-budget", "256", "--eval-games", "0"]
    mock_net = Mock()
    mock_net.cfg.rule_format = "tree-v1"
    calls = []
    def capture(**kw):
        assert kw["mode"] == "four_cell"
        calls.append((kw["solver_budget"], kw["max_turn_span"], kw["tactical_margin"]))
        return SimpleNamespace(finished=[], elapsed_sec=0., locked={}), None
    def fake_receipt(path, **kw):
        if path.parent.name == "diag71":
            (stub/"runtime_v9.json").write_text("{}")
            (stub/"group_C/gen_001").mkdir(parents=True)
            (stub/"group_C/gen_001/summary.json").write_text("{}")
        path.parent.mkdir(exist_ok=True)
        path.write_text("{}")
    with ExitStack() as m:
        m.enter_context(patch.object(sys, "argv", argv))
        m.enter_context(patch.object(trainer.torch.optim, "AdamW", return_value=None))
        m.enter_context(patch.object(trainer, "train_epoch_on_samples", side_effect=AssertionError("no training")))
        m.enter_context(patch.object(trainer, "_diagnostic", side_effect=fake_receipt))
        m.enter_context(patch.object(trainer, "run_v9_wave", side_effect=capture))
        m.enter_context(patch.multiple(trainer, weights_sha256=lambda n:"stub", load_checkpoint=lambda *a:(mock_net,{}),
            _resume_generation=lambda *a,**kw:dict(saved,checkpoint_sha256="unit"),
            _proposal_gate=lambda _:dict(proceed=True), summarize_four_cell=lambda _: {},
            evaluate_exit_curve=lambda **kw:dict(j_means={},cell_weights_272=prev)))
        trainer.run_campaign(trainer.parse_args())
    assert calls == [(256, 2, .14), (256, 2, .14)]


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder:
        check_entropy()
        check_replay(Path(folder))
        check_recipe(Path(folder))
    print("PASS: owner-only vector entropy, indexed replay, exact EMA resume, pre/post teacher parity")
