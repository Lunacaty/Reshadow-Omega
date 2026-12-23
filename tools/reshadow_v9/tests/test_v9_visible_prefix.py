"""public/7: executable counterexamples, no optimizer step or service."""
import numpy as np
import torch
from tools.reshadow_v9.wave_client import _VisibleHistory
from tools.reshadow_v9.tests.test_v9_frozen_controls import model, rejects


def test_visible_history():
    h = _VisibleHistory()
    trace = np.arange(401 * 32).reshape(401, 32).astype(np.float32)
    def append(lane, seat, offset, end, parent=0):
        meta = np.zeros((1, 16), np.int32)
        meta[0, [0, 1, 4, 7, 15]] = lane, parent, seat, end, offset
        x = trace[offset:end]
        ids = np.arange(offset, end, dtype=np.int32)[None]
        _, ev, src, dest, prefix = h.expand(meta, x[None], ids, -ids)
        np.testing.assert_array_equal(ev[0, :end], trace[:end])
        np.testing.assert_array_equal(src[0, :end], np.arange(end))
        np.testing.assert_array_equal(dest[0, :end], -np.arange(end))
        return prefix[0][0]
    early = append(1, 0, 0, 10)
    append(1, 1, 0, 30)
    append(1, 0, 10, 192)
    append(1, 1, 30, 34)
    append(1, 0, 192, 401)
    np.testing.assert_array_equal(early, trace[:10])
    assert not early.flags.writeable
    rejects(lambda: append(1, 0, 2, 3), "out of sync")
    append(2, 0, 0, 401, 1)
    append(3, 0, 0, 401, 1)
    assert sorted(h.rows) == [(2, 0), (3, 0)]


@torch.inference_mode()
def test_age_and_order():
    torch.manual_seed(905)
    net = model()
    memory = net.event_memory
    events = torch.zeros(1, 401, 32)
    valid = torch.ones(1, 401, dtype=torch.bool)
    baseline, embeddings, _ = memory(events, valid)
    assert embeddings[0].unique(dim=0).shape[0] == 401
    events[0, 0, 8] = 1
    revised, _, _ = memory(events, valid)
    assert float((revised - baseline).abs().max()) > 1e-6
    # A,B,C vs A,C,B: first target unchanged; a set remains invariant.
    pool = net.action_scorer._pool_csr_materials
    ent = torch.randn(1, 3, net.cfg.state_dim)
    ptr, idx = torch.tensor([0, 3, 6]), torch.tensor([0, 1, 2, 0, 2, 1])
    unordered = pool(ent, ptr, idx, 1, 2, torch.zeros(1, 2))
    ordered = pool(ent, ptr, idx, 1, 2, torch.ones(1, 2))
    torch.testing.assert_close(unordered[:, 0], unordered[:, 1])
    assert not torch.allclose(ordered[:, 0], ordered[:, 1])


if __name__ == "__main__":
    test_visible_history()
    test_age_and_order()
    print("PASS: 401 unique ages; seat/fork prefix isolation; ordered vs unordered choices")
