"""Read each newly sealed C1 batch once. The trainer never imports this file."""
from pathlib import Path
import argparse
import fcntl
import json
import time
from program_readout import read, digest


def follow(job, source, output, first, hours):
    output.mkdir(parents=True,exist_ok=True)
    lock=(output/"observe.lock").open("a+")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    contract=json.loads((job/"contract.json").read_bytes())
    end=time.monotonic()+hours*3600
    while True:
        for path in sorted(job.glob("g???_*.seal.json")):
            gen=int(path.name[1:4])
            stage=path.name.split("_",1)[1].split(".")[0]
            if not first<=gen<=contract["stop"] or stage not in ("collect","direct","coupled"):
                continue
            dest=output/path.name.replace(".seal.",".")
            if dest.exists():continue
            stamp=json.loads(path.read_bytes())
            folder=source/stamp["directory"]
            if folder.parent!=source or digest(folder/"summary.json")!=stamp["hash"]:
                raise ValueError("uncommitted stage")
            data=read(folder)
            data.update(generation=gen,mode=stage)
            temp=dest.with_suffix(".pending")
            temp.write_text(json.dumps(data,ensure_ascii=False,indent=1)+"\n",encoding="utf8")
            temp.replace(dest)
            print(gen,stage,data["all"],{k:r["net"] for k,r in data["decks"].items()},flush=True)
        if (job/"result.code").is_file() or (job/"STOP").exists() or time.monotonic()>end:
            return
        time.sleep(25)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for name in ("job","source","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--first",type=int,required=True)
    parser.add_argument("--hours",type=float,default=12)
    follow(**vars(parser.parse_args()))
