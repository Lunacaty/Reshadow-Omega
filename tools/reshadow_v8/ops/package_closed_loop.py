"""Build a private inference-only Linux/CUDA package.

Use the verified r29 runtime for unchanged standard libraries only. The
engine, rules, roster, and actor are matched to the actual R40 hash table,
not to the local working tree. No optimizer or self-play archive is shipped.
"""
from pathlib import Path,PurePosixPath
import ast,io,tarfile,hashlib,json,os,argparse

def checksum(raw):
    return hashlib.sha256(raw).hexdigest()

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def safe(k):
    p=PurePosixPath(k)
    return not p.is_absolute() and "\\" not in k and ":" not in k and ".." not in p.parts and k==str(p)

def verified(p):
    if p.is_symlink() or not p.is_file() or digest(p)!=Path(str(p)+".sha256").read_text().split()[0]:
        raise ValueError("unsealed "+p.name)
    return tarfile.open(p,"r|gz")

def show(root,name):
    dest=root/"candidates"
    if not dest.is_dir() or dest.is_symlink():raise ValueError("candidate location")
    def commit(path,data):
        if path.exists():
            if path.is_symlink() or digest(path)!=checksum(data):raise ValueError("different "+path.name)
        else:
            with path.open("xb") as f:f.write(data)
    payload={};modes={}
    def put(key,raw,expected=None,exe=False):
        if not safe(key) or key in payload or (expected and checksum(raw)!=expected):raise ValueError(key)
        payload[key]=raw;modes[key]=0o700 if exe else 0o600
    with verified(root/"e291-planning-weight.tar.gz") as t:
        for f in t:
            if not f.isfile() or not safe(f.name):raise ValueError(f.name)
            if f.name.startswith("job/") and f.name.endswith(".py"):
                if f.name[4:] not in ("mentor_cycle.py","skill_witness.py"):
                    put("ops/"+f.name[4:],t.extractfile(f).read())
            if f.name=="e291/planner.pt":put("planner.pt",t.extractfile(f).read())
            if f.name=="e291/summary.json":facts=json.load(t.extractfile(f))
    if not facts["all_tensors_equal"] or facts["sha"]!=checksum(payload["planner.pt"]):
        raise ValueError("artifact identity")
    commit(dest/(name+".pt"),payload["planner.pt"])
    commit(dest/(name+".pt.sha256"),(facts["sha"]+"  "+name+".pt\n").encode())
    put("evidence/tensors.json",(json.dumps(facts,indent=2)+"\n").encode())
    with verified(root/"r40-serving-layer.tar.gz") as t:
        for f in t:
            if not f.isfile() or not safe(f.name):raise ValueError(f.name)
            data=t.extractfile(f).read()
            if f.name=="runtime.json":runtime=json.loads(data)
            elif f.name=="bin/DeckSearch.dll" or f.name.startswith("tools/reshadow_v8/"):
                put(f.name,data)
            else:raise ValueError("extra overlay data")
    with tarfile.open(root/"reshadow-v8-r29.tar.gz","r|gz") as t:
        for item in t:
            if not item.isfile() or not item.name.startswith("reshadow-v8-r29/"):continue
            k=item.name[len("reshadow-v8-r29/"):]
            if k in runtime["files"] and k not in payload:
                put(k,t.extractfile(item).read(),runtime["files"][k],bool(item.mode&0o100))
    for k,v in runtime["files"].items():
        if k not in payload or checksum(payload[k])!=v:raise ValueError("different runtime "+k)
    if len([k for k in payload if k.startswith("roster/")])!=14:raise ValueError("roster drift")
    for key,where in (("closed_loop.py","ops/closed_loop.py"),("run_closed_loop.py","run.py")):
        put(where,Path(__file__).with_name(key).read_bytes())
    if checksum(payload["ops/closed_loop.py"])!=runtime["launcher"]:raise ValueError("untested launcher")
    for k,data in payload.items():
        if k.endswith(".py"):compile(data,k,"exec")
    put("README.md",("""# Reshadow V8 · R40 / E291 一体策略

这是独立推理与对照用候选包，保留 CPU 直出包 E260 作为另一个可选入口。此包需要 Linux、CUDA、Python 3.12、PyTorch 2.11 和 NumPy，附上对局引擎、14 套牌、规则表及全部推理参数，无真人数据、回放、评测对局和优化器。

- `python -B run.py --inspect` 只检查文件，无需 GPU。
- `python -B run.py --out 独立新目录 --seed 新随机种子 --plan challenger --opening direct` 一组 784 局对照开局，比较整段计划与直出，开局均 G81。
- `--plan direct --opening challenger` 单独比较换牌。可在直接策略、双侧计划与仅候选计划间切换，不能选两边完全相同。每一项 `direct` 表示双侧都走原路径，`both` 表示双方都启用，`challenger` 表示仅候选启用。
- 实战决策通过 `ops/closed_loop.py` 的 ClosedLoop 接收引擎提供的公开张量与合法菜单。每局、每座、每个假想分支隔离记忆。参数解包只在加载时使用临时目录。审计单独进行，严禁拿评测轨迹训练。
""").encode())
    info=dict(name=name,version=facts["version"],engine=runtime["files"]["bin/DeckSearch.dll"],
              weights=facts["sha"],files={k:checksum(d) for k,d in payload.items()},
              reserved=runtime["reserved"],split="evaluation only")
    put("release.json",(json.dumps(info,sort_keys=True,indent=2)+"\n").encode())
    output=dest/(name+".tar.gz")
    with tarfile.open(output,"x:gz",compresslevel=3) as t:
        for key,data in sorted(payload.items()):
            member=tarfile.TarInfo(name+"/"+key);member.size=len(data);member.mode=modes[key]
            t.addfile(member,io.BytesIO(data))
    signature=digest(output)
    commit(dest/(output.name+".sha256"),(signature+"  "+output.name+"\n").encode())
    print("CANDIDATE",facts["sha"],len(payload),output.stat().st_size,signature)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    c=p.parse_args()
    show(c.root,"v8-closed-loop-e291")
