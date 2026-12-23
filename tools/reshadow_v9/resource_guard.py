"""Optional co-tenant guard for a lower-priority campaign. Never controls the other job."""
import json
import os
from pathlib import Path
import shutil
import time

import torch


_next_poll = 0.
_peer = None
_root = None
_minimum = 0


def configure(root, device):
    global _peer, _root, _minimum
    _root=Path(root).resolve()
    _minimum=int(os.getenv("RESHADOW_V9_MIN_FREE_MB","0"))*1_000_000
    limit=float(os.getenv("RESHADOW_V9_CUDA_FRACTION","1"))
    if not 0<limit<=1 or _minimum<0:
        raise ValueError("invalid campaign limits")
    if limit<1 and device.type=="cuda":
        index = torch.cuda.current_device() if device.index is None else device.index
        torch.cuda.set_per_process_memory_fraction(limit,index)
    peer=os.getenv("RESHADOW_V9_YIELD_TO","")
    if peer:
        p=(_root.parent/peer).resolve()
        if not p.is_dir() or p.parent!=_root.parent or p==_root:
            raise ValueError("peer must be a sibling campaign")
        _peer=p
    poll(True)


def poll(force=False):
    global _next_poll
    if not (_minimum or _peer is not None):
        return
    t=time.monotonic()
    if t<_next_poll and not force:
        return
    _next_poll=t+2.
    if _minimum and shutil.disk_usage(_root).free<_minimum:
        raise RuntimeError("disk reserve reached; pause at last closed generation")
    if _peer is None:
        return
    def updating():
        try:
            d=json.loads((_peer/"public.json").read_bytes())
            return str(d["phase"]).endswith("_train")
        except FileNotFoundError:
            return False
    if not updating():
        return
    if torch.cuda.is_initialized():
        torch.cuda.empty_cache()
    print(f"[V9-Share] yielding GPU to {_peer.name} optimizer",flush=True)
    while updating():
        if time.monotonic()-t>300:
            raise RuntimeError("peer in train stage for over 300 s; preserving its priority")
        time.sleep(2)
    print("[V9-Share] optimizer released",flush=True)
