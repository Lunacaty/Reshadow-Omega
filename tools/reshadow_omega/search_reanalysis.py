"""Search advice produced from replayed close states, outside the on-policy trajectory."""
import json
import math
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from train_omega import build_traj_dtype
from training_columns import COLUMN_TYPES, CURRENT_EPISODE, DecisionPages, materialize_episode_frames, split_episode_frames
from training_state import file_digest


STATE_FIELDS = ("card_idx", "pad_mask", "feats", "own_bag", "opp_bag", "opp_clan")
ACTION_FIELDS = ("act_kind", "act_src", "act_dst", "act_feats", "legal_mask")
SEARCH_PHASE = 4 | 8 | (5 << 4)  # Valid target marker, unknown terminal outcome, LabelSource.Search.


class SearchAdvice:
    def __init__(self, rows, values, evidence, sampling_temperature=1.0):
        self.rows = rows
        self.pages = DecisionPages(rows)
        self.values = values
        self.evidence = evidence
        self.sampling_temperature = sampling_temperature
        head_rows = rows[self.pages.heads] if len(self.pages.heads) else rows[:0]
        self._state_cache = {
            field: torch.from_numpy(np.array(head_rows[field], dtype=COLUMN_TYPES[field], copy=True, order="C"))
            for field in STATE_FIELDS
        }
        self._values_cache = torch.from_numpy(np.array(values, copy=True, order="C"))
        self._device_cache = {}

    def batches(self, updates, batch_size):
        heads = self.pages.heads
        if not len(heads) or updates < 1 or batch_size < 1:
            return {}
        eff_batch = max(batch_size, math.ceil(len(heads) / updates))
        order = torch.randperm(len(heads)).numpy()
        batches = np.array_split(order, math.ceil(len(heads) / eff_batch))
        steps = np.linspace(0, updates - 1, num=len(batches), dtype=np.int64)
        return dict(zip(steps.tolist(), batches))

    def _preload(self, device):
        if device.type != "cuda":
            return None
        if device not in self._device_cache:
            fields = (*ACTION_FIELDS, "target_pol")
            action_bytes = sum(self.rows[key].size * np.dtype(COLUMN_TYPES[key]).itemsize for key in fields)
            state_bytes = sum(t.nbytes for t in self._state_cache.values()) + self._values_cache.nbytes
            limit = min(256 << 20, torch.cuda.mem_get_info(device)[0] // 8)
            self._device_cache[device] = None
            if action_bytes + state_bytes <= limit:
                try:
                    self._device_cache[device] = (
                        {key: value.to(device) for key, value in self._state_cache.items()},
                        {key: torch.from_numpy(np.array(self.rows[key], dtype=COLUMN_TYPES[key], order="C")).to(device)
                         for key in fields},
                        self._values_cache.to(device),
                    )
                except torch.OutOfMemoryError:
                    # The learner or another process can grow between mem_get_info and allocation.
                    pass
        return self._device_cache[device]

    def _batch_tensors(self, indices, device):
        heads = self.pages.heads[indices]
        width = self.pages.width(heads)
        resident = self._preload(device)
        if resident is not None:
            states, actions, values = resident
            ids = torch.as_tensor(indices, dtype=torch.long, device=device)
            if width == 1:
                heads_t = torch.as_tensor(heads, dtype=torch.long, device=device)
                return (tuple(states[field][ids] for field in STATE_FIELDS),
                        tuple(actions[field][heads_t] for field in ACTION_FIELDS),
                        actions["target_pol"][heads_t], values[ids])
            counts = np.fromiter((self.pages.wide.get(int(head), 1) for head in heads), np.int64, count=len(heads))
            offsets = np.arange(width)
            valid = torch.as_tensor(offsets < counts[:, None], device=device)
            rows = torch.as_tensor(heads[:, None] + np.minimum(offsets, counts[:, None] - 1), device=device)

            def action_tensor(key):
                value = actions[key][rows]
                mask = valid.reshape(*valid.shape, *([1] * (value.ndim - 2)))
                return value.masked_fill(~mask, 0).flatten(1, 2)

            return (tuple(states[field][ids] for field in STATE_FIELDS),
                    tuple(action_tensor(field) for field in ACTION_FIELDS),
                    action_tensor("target_pol"), values[ids])

        actions = self.pages.actions(self.rows[heads], heads, width)
        # 249.md 7.3 修复：消除每批 pin_memory() 触发 Windows WDDM cudaHostAlloc 全局同步，并复用预物化状态张量
        idx_t = torch.as_tensor(indices, dtype=torch.long)
        def act_tensor(source, field):
            column = np.array(source[field], dtype=COLUMN_TYPES[field], copy=True, order="C")
            return torch.from_numpy(column).to(device)

        return (
            tuple(self._state_cache[field][idx_t].to(device) for field in STATE_FIELDS),
            tuple(act_tensor(actions, field) for field in ACTION_FIELDS),
            act_tensor(actions, "target_pol"),
            self._values_cache[idx_t].to(device),
        )

    def losses(self, model, indices, device, zero_shot_mask, card_tables, mask_mulligan_heuristics=False):
        state_t, act_t, target, value_target = self._batch_tensors(indices, device)
        if mask_mulligan_heuristics:
            mull_rows = (state_t[2][:, 0, 24] - 0.5).abs() < 0.1
            af = act_t[3].clone()
            af[:, :, 5:7].masked_fill_(mull_rows[:, None, None], 0.0)
            act_t = (*act_t[:3], af, act_t[4])
        legal = act_t[-1]
        logits, value_logits, *_ = model(
            *state_t,
            *act_t,
            training_mode=False, zero_shot_mask=zero_shot_mask, precomputed_tables=card_tables,
            output_mode=2)
        logp = F.log_softmax((logits.float() / self.sampling_temperature).masked_fill(~legal, -1e9), dim=-1)
        free = legal.sum(dim=-1) > 1
        per_row_kl = F.kl_div(logp, target, reduction="none").sum(dim=-1)
        policy_kl = torch.where(free, per_row_kl, 0.0).sum() / free.sum().clamp_min(1)
        policy_kl = policy_kl * self.sampling_temperature ** 2
        wdl_logp = F.log_softmax(value_logits.float(), dim=-1)
        if value_target.ndim == 2:
            value_loss = -(value_target * wdl_logp).sum(dim=-1).mean()
        else:
            wdl = wdl_logp.exp()
            # 263.md 4.3：v1 标量 MSE 乘 4.0 对齐 v2 WDL 交叉熵梯度量级
            value_loss = 4.0 * F.mse_loss(wdl[:, 2] + 0.5 * wdl[:, 1], value_target)
        return policy_kl, value_loss


def load_search_advice(path, num_cards, expected_teacher, validation_lineages, audit):
    source = Path(path).resolve()
    sidecar = Path(str(source) + ".reanalyze.json")
    metadata = json.loads(sidecar.read_text(encoding="utf-8"))
    digest = file_digest(source)
    protocol = metadata.get("protocol")
    if (protocol not in ("omega-search-reanalysis-v1", "omega-search-reanalysis-v2")
            or str(metadata.get("trajectorySha256", "")).lower() != digest
            or not expected_teacher
            or str(metadata.get("teacherFingerprint", "")).upper() != expected_teacher.upper()):
        raise ValueError("Reanalysis trajectory does not match its sidecar and frozen teacher")
    has_wdl = protocol == "omega-search-reanalysis-v2"
    temperature = metadata.get("samplingTemperature", 1.0)
    if not isinstance(temperature, (float, int)) or not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid search sampling temperature")
    roots = {}
    for root in metadata["roots"]:
        episode, lineage, value = root["episode"], root["lineage"], root["value"]
        if (type(episode) is not int or episode in roots or type(lineage) is not int
                or not math.isfinite(value) or not 0.0 <= value <= 1.0):
            raise ValueError("Invalid or duplicate reanalysis root metadata")
        roots[episode] = (lineage, value)

    dtype = build_traj_dtype(num_cards)
    first, second = split_episode_frames([source], dtype)
    frames = sorted(first + second, key=lambda frame: frame[1])
    if {frame[1] for frame in frames} != roots.keys() or any(frame[5] not in (b"OTRAJ003", CURRENT_EPISODE) for frame in frames):
        raise ValueError("Reanalysis roots do not match the trajectory episodes")
    rows = materialize_episode_frames(frames, dtype)
    pages = DecisionPages(rows)
    head_indices = np.cumsum([0] + [frame[4] for frame in frames[:-1]])
    target = rows["target_pol"]
    if (not np.array_equal(pages.heads, head_indices)
            or np.any((rows["phase_flag"] & 127) != SEARCH_PHASE)
            or not np.isfinite(rows["feats"]).all() or not np.isfinite(rows["act_feats"]).all()
            or not np.isfinite(target).all() or np.any(target < 0)
            or np.any(target[rows["legal_mask"] == 0] != 0)
            or not np.allclose(np.add.reduceat(target.sum(axis=-1), head_indices), 1.0, rtol=0, atol=1e-4)):
        raise ValueError("Invalid reanalysis decision pages or search probabilities")
    if (np.any(rows["card_idx"] >= num_cards) or np.any(rows["card_idx"] < -num_cards - 1)
            or np.any(rows["true_slot_cards"] < -1) or np.any(rows["true_slot_cards"] >= num_cards)):
        raise ValueError("Invalid card index in reanalysis observations")
    audit_result = audit(rows[head_indices])
    if not audit_result["clean"]:
        raise ValueError(f"Zero-shot exposure in reanalysis targets: {audit_result}")

    keep = [roots[frame[1]][0] not in validation_lineages for frame in frames]
    chosen = rows[np.repeat(keep, [frame[4] for frame in frames])]
    scores = np.array([roots[frame[1]][1] for frame in frames], np.float32)
    if has_wdl:
        wdl = rows["aux_targets"][head_indices, :3]
        if (not np.isfinite(wdl).all() or np.any(wdl < 0)
                or not np.allclose(wdl.sum(axis=1), 1, rtol=0, atol=1e-4)
                or not np.allclose(wdl[:, 2] + .5 * wdl[:, 1], scores, rtol=0, atol=1e-5)):
            raise ValueError("Invalid binary search WDL targets")
        values = wdl[keep]
    else:
        values = scores[keep]
    evidence = {"teacherFingerprint": metadata["teacherFingerprint"], "trajectorySha256": digest,
                "manifestSha256": file_digest(sidecar), "roots": len(frames), "usedRoots": len(values),
                "validationLineageExclusions": len(frames) - len(values), "exposureAudit": audit_result}
    return SearchAdvice(chosen, values, evidence, temperature)
