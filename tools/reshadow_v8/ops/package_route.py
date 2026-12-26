"""Rebuild a portable candidate from an actual sealed independent trial.
No live workspace imports enter the policy. No training games or private
hands are bundled. Only the offline report and launcher come from this tree.
"""
import argparse,hashlib,io,json,tarfile
from pathlib import Path


def digest(data):return hashlib.sha256(data).hexdigest()


def archive(folder,job):
    f,=folder.glob(job+"-*.tar.gz")
    want=Path(str(f)+".sha256").read_text().split()[0]
    with f.open("rb") as h:
        if hashlib.file_digest(h,"sha256").hexdigest()!=want:raise ValueError(str(f))
    return tarfile.open(f)


def pack(root,job,version,lanes):
    files={};folder=f"reshadow-v8-{job}"
    def put(name,data,check=None,execute=False):
        if name in files or Path(name).is_absolute() or ".." in Path(name).parts:raise ValueError(name)
        if check and digest(data)!=check:raise ValueError("provenance mismatch "+name)
        files[name]=(data,execute)
    with archive(root,job) as t:
        def read(name):return t.extractfile(name).read()
        protocol=json.loads(read(job+"/protocol.json"))
        outcome=json.loads(read(job+"/summary.json"))
        if (read("jobs/"+job+"/result.code").strip()!=b"0" or protocol["split"]!="evaluation only"
            or outcome["unknown"] or outcome["unchanged_mismatch"] or outcome["incomplete"]):
            raise ValueError("ineligible trial")
        if digest(read(job+"/arena/games.jsonl"))!=outcome["receipt"]:raise ValueError("lineage")
        entry=read("jobs/"+job+"/start.sh").decode().split()
        if entry[entry.index("--lanes")+1]!=str(lanes):raise ValueError("lane count")
        flags=["--bridge"] if protocol.get("bridge_goal") else []
        if protocol.get("exchange"):flags.append("--exchange")
        if protocol.get("exercise"):flags.append("--exercise")
        if protocol.get("renew"):flags.append("--renew")
        if protocol.get("portfolio"):flags.append("--portfolio")
        if protocol.get("demand"):flags.extend(["--demand",protocol["demand"]])
        route=entry[entry.index("--route")+1].strip('"').split("/")
        model,weight=route[-2:]
        for item in t:
            if item.name.startswith("jobs/"+job+"/") and item.name.endswith(".py"):
                name=item.name.rsplit("/",1)[1]
                check={"wave.py":"bridge","development.py":"script","chance_arms.py":"proposal",
                       "bridge_controller.py" if "--bridge" in flags else "route_control.py":"executor"}.get(name)
                put("ops/"+name,read(item.name),protocol[check] if check else None)
        for name in ("summary","protocol"):put("evidence/"+name+".json",read(job+"/"+name+".json"))
    with tarfile.open(root/"reshadow-v8-r29.tar.gz") as t:
        old="reshadow-v8-r29/"
        prior=json.loads(t.extractfile(old+"release.json").read())
        for item in t:
            if not item.isfile() or not item.name.startswith(old):continue
            key=item.name[len(old):]
            if key=="bin/DeckSearch.dll":continue
            if key.startswith(("bin/","tools/reshadow_v8/","roster/","game/")) or key=="rules.json" or key in [
                    "weights/"+x for x in ("v8_gen081.pt","inventory.pt","hand.pt","timeline.pt")]:
                put(key,t.extractfile(item).read(),prior["sha256"][key],bool(item.mode&0o100))
    with tarfile.open(root/(version+"-wave.tgz")) as t:
        put("bin/DeckSearch.dll",t.extractfile("bin/DeckSearch.dll").read(),protocol["engine"])
        for item in t:
            if item.name.endswith(".cs"):put(item.name,t.extractfile(item).read())
    models={"init":"v8_gen081.pt","life":"inventory.pt","hand":"hand.pt","critic":"timeline.pt",
            "producer":"producer.pt","alloc":"allocate.pt","route":weight}
    if not protocol.get("producer"):del models["producer"]
    if not protocol.get("allocator"):del models["alloc"]
    for src,key in (("e141","producer"),("e176","alloc"),(model,"route")):
        if key not in models:continue
        with archive(root,src) as t:
            name=models[key]
            put("weights/"+name,t.extractfile(src+"/"+name).read())
            if key=="route":
                for item in t:
                    if item.name.startswith("jobs/"+model+"/") and item.name.endswith(".py"):
                        put("train/"+item.name.split("/")[-1],t.extractfile(item).read())
    for key,name in models.items():
        if digest(files["weights/"+name][0])!=protocol[{"init":"weights","alloc":"allocator"}.get(key,key)]:
            raise ValueError("model mismatch "+name)
    put("wave.py",files["ops/wave.py"][0])
    for src,key in (("run_route_release.py","run.py"),("paired_route_report.py","ops/paired_route_report.py"),
                    ("route_bottlenecks.py","ops/route_bottlenecks.py")):
        put(key,Path(__file__).with_name(src).read_bytes())
    put("README.md",("""# Reshadow V8 研究快照

`python -B run.py --inspect` 可离线校验全部封存文件。评测使用 Linux、CUDA、Python 3.12、NumPy 和 PyTorch，版本见 release.json。运行 `python -B run.py --seed 新整数 --out 新目录` 会生成 784 组同起手对照。可用 --count 设为 784 的正整数倍。

对照共享 G81、R28 换牌和相同预算的公开战术搜索。只有候选策略会比较跨回合计划。evidence 保存原始汇总，新评测只写到指定目录。analysis 为赛后验收，严禁回流到训练。训练入口留在 train，训练所需历史语料单独保存。
""").encode())
    for k,(data,_) in files.items():
        if k.endswith(".py"):compile(data,k,"exec")
    meta=dict(name=folder,models=models,flags=flags,solver=protocol["solver"],samples=protocol["samples"],
              lanes=lanes,sealed=sorted(set(prior["sealed"]+[75020219,75020641,protocol["seed"]])),
              sha256={key:digest(data) for key,(data,_) in files.items()})
    for k in ("python","numpy","torch"):meta[k]=prior[k]
    put("release.json",json.dumps(meta,indent=2,sort_keys=True).encode())
    dest=root/(folder+".tar.gz")
    with tarfile.open(dest,"x:gz",compresslevel=4) as t:
        for key,(data,exe) in sorted(files.items()):
            info=tarfile.TarInfo(folder+"/"+key)
            info.size=len(data);info.mode=0o700 if exe else 0o600
            t.addfile(info,io.BytesIO(data))
    with dest.open("rb") as h:signature=hashlib.file_digest(h,"sha256").hexdigest()
    Path(str(dest)+".sha256").write_text(signature+"  "+dest.name+"\n")
    print(dest,len(files),signature)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("job")
    p.add_argument("version")
    p.add_argument("lanes",type=int)
    c=p.parse_args();pack(c.root,c.job,c.version,c.lanes)
