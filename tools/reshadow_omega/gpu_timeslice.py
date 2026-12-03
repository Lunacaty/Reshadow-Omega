"""Opt-in cooperative GPU microbatch arbitration for the remote Linux worker.

Inference and learning share a lease at batch boundaries. Initialization and
host/device transfers are outside this service quota; this is not GPU isolation.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import threading
import time

_local = threading.local()


@contextmanager
def gpu_slice(role, synchronize=None, directory=None):
    root = directory or os.environ.get("OMEGA_GPU_SLICE_DIRECTORY")
    if not root or getattr(_local, "held", False):
        yield
        return
    if role not in ("inference", "learning"):
        raise ValueError("Unknown GPU service role")
    if os.name != "posix":
        raise RuntimeError("Shared GPU microbatch arbitration requires the remote Linux worker")
    import fcntl
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    request = root / f"{role}.{os.getpid()}.{threading.get_ident()}.pending"
    request.touch()
    other = "learning" if role == "inference" else "inference"
    quotas = {"inference": 3, "learning": 1}
    started = time.monotonic()
    waiting = time.perf_counter()
    try:
        with (root / "lease.lock").open("a+") as lease:
            while True:
                fcntl.flock(lease, fcntl.LOCK_EX)
                state_path = root / "state.json"
                state = json.loads(state_path.read_text()) if state_path.exists() else {"role": role, "batches": 0}
                pending_other = False
                for pending in root.glob(other + ".*.pending"):
                    try:
                        os.kill(int(pending.name.split(".")[1]), 0)
                        pending_other = True
                    except ProcessLookupError:
                        pending.unlink(missing_ok=True)
                if not pending_other or state["role"] != role or state["batches"] < quotas[role]:
                    break
                fcntl.flock(lease, fcntl.LOCK_UN)
                if time.monotonic() - started > 120:
                    raise TimeoutError("GPU microbatch lease has made no progress for 120 seconds")
                time.sleep(.001)
            acquired = time.perf_counter()
            _local.held = True
            try:
                try:
                    yield
                finally:
                    if synchronize is not None:
                        synchronize()
            finally:
                _local.held = False
                completed = time.perf_counter()
                batches = state["batches"] + 1 if state["role"] == role else 1
                temporary = root / "state.tmp"
                temporary.write_text(json.dumps({"role": role, "batches": batches}))
                os.replace(temporary, state_path)
                with (root / "service.jsonl").open("a") as log:
                    log.write(json.dumps({"pid": os.getpid(), "role": role,
                        "waitingSeconds": acquired - waiting, "serviceSeconds": completed - acquired,
                        "completedUnix": time.time()}) + "\n")
                fcntl.flock(lease, fcntl.LOCK_UN)
    finally:
        request.unlink(missing_ok=True)
