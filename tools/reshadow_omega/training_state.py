"""Atomic optimizer checkpoints, distinct from inference-only model weights."""
import hashlib
import json
import os
import random
import tempfile
from pathlib import Path

import numpy as np
import torch


def file_digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def training_identity(args):
    ignored = {"out_ckpt", "out_rnet", "out_metrics", "resume_training_state",
               "checkpoint_every", "stop_after_steps", "verify_preloaded_batches",
               "prefetch_training", "auto_prefetch_training", "preload_training", "verify_cache"}
    ignored.add("columnar_cache")
    files = {"ast_bank", "traj_files", "replay_bc_file", "counterfactual_file", "init_ckpt", "rnad_anchor", "calibration_traj_files"}
    config = {key: value for key, value in vars(args).items() if key not in ignored | files}
    config["columnar_cache"] = bool(getattr(args, "columnar_cache", None))
    config["gpuMicrobatchArbitration"] = bool(os.environ.get("OMEGA_GPU_SLICE_DIRECTORY"))
    for key in sorted(files):
        value = getattr(args, key, None)
        if not value:
            config[key] = None
        else:
            paths = value if isinstance(value, list) else [value]
            existing = [path for path in paths if path and os.path.isfile(path)]
            config[key] = None if not existing else [
                {"name": Path(path).name, "sha256": file_digest(path),
                 "lineage": file_digest(lineage) if (lineage := Path(str(path) + ".split-lineage.json")).is_file() else None}
                for path in existing]
    directory = Path(__file__).parent
    config["source"] = {name: file_digest(directory / name)
                        for name in ("train_omega.py", "omega_core.py", "omega_optim.py", "training_state.py",
                                     "training_columns.py", "gpu_timeslice.py")}
    config["runtime"] = {"torch": str(torch.__version__), "numpy": np.__version__,
                         "cuda": torch.version.cuda,
                         "device": torch.cuda.get_device_name() if torch.cuda.is_available() else "cpu"}
    encoded = json.dumps(config, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {"sha256": hashlib.sha256(encoded.encode()).hexdigest(), "inputs": config}


def atomic_save(value, path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(descriptor, "wb") as output:
            torch.save(value, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def capture_rng():
    return {"torch": torch.get_rng_state(), "numpy": np.random.get_state(),
            "python": random.getstate(),
            "cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else []}


def restore_rng(state):
    torch.set_rng_state(state["torch"])
    np.random.set_state(state["numpy"])
    random.setstate(state["python"])
    if state["cuda"]:
        torch.cuda.set_rng_state_all(state["cuda"])


def load_training_state(path, identity):
    # This is a locally produced optimizer checkpoint, containing NumPy RNG objects.
    state = torch.load(path, map_location="cpu", weights_only=False)
    if state.get("version") != 1 or state.get("identity") != identity:
        raise ValueError("Training checkpoint input/source/runtime fingerprint mismatch")
    return state
