"""Export the frozen disagreement ranker; compare every recorded public input."""
from pathlib import Path
import argparse,subprocess,struct,json
import numpy as np
import torch
from wave import save,sha,semantics,V8RuleBank
from transaction_map import PanelNet,REV,encode,predict,read
def run(c):
    c.out.mkdir();torch.set_num_threads(1)
    model=c.source/"reactive.pt";matrix=c.recovered/"transactions.npz"
    prior=read(c.source/"summary.json");panel=read(c.recovered/"summary.json")
    if (prior["version"]!=REV or not prior["trial"] or prior["sha"]!=sha(model) or
        prior["recovery"]!=sha(c.recovered/"summary.json") or panel["wire"]!=sha(c.recovered/"observations.bin")
        or panel["tape"]!=sha(matrix) or not panel["hashes_verified"]==prior["matched"]):
        raise ValueError("unapproved panel")
    task=read(c.observed/"protocol.json")
    if task["split"]!="train" or prior["observed"]!=sha(c.observed/"summary.json"):
        raise ValueError("training only")
    bank=V8RuleBank.from_json(c.bank)
    table=c.out/"semantics.bin";semantics(table,bank)
    if prior["bank"]!=bank.rules_hash or sha(table)!=sha(c.observed/"semantics.bin"):raise ValueError("changed game")
    blob=torch.load(model,weights_only=True,map_location="cpu")
    if blob["version"]!=REV or len(blob["states"])!=3 or blob["cut"]!=prior["cut"]:raise ValueError("changed member")
    nets=[]
    binary=c.out/"ask.bin"
    with binary.open("xb") as f:
        f.write(b"V8ASK071"+bytes.fromhex(sha(table))+struct.pack("<f",prior["cut"]))
        for state in blob["states"]:
            net=PanelNet();net.load_state_dict(state,strict=True);nets.append(net.eval())
            for layer in ("public.0","public.1","public.4","action.0","action.2","joint.0","joint.3"):
                for key in ("weight","bias"):
                    f.write(state[layer+"."+key].numpy().astype("<f4").tobytes())
    with np.load(matrix,allow_pickle=False) as data:
        ids=data["index"];z=encode(data["g"],data["x"],data["count"],data["primary"],data["secondary"])
    with torch.inference_mode():
        post=torch.stack([net(torch.as_tensor(z)).softmax(-1) for net in nets]).mean(0).numpy()
        _,expected,_=predict(post)
    games={r["id"]:r["panel"] for r in map(json.loads,(c.observed/"arena/games.jsonl").open()) if not r["id"]%4}
    columns=c.out/"inputs.bin";output=c.out/"probabilities.bin"
    with (c.recovered/"observations.bin").open("rb") as inp,columns.open("xb") as out:
        for i in ids:
            idx,e,m=struct.unpack("<iii",inp.read(12));p=games[4*i]
            if idx!=i:raise ValueError("group order")
            out.write(struct.pack("<iiii",e,m,p["first"],p["alternative"]))
            out.write(inp.read(4*(16+52*e+172*m)))
        if inp.read():raise ValueError("extra inputs")
    subprocess.run(["dotnet","bin/DeckSearch.dll","--v8-wave","--ask-parity",str(columns),
        "--query-map",str(binary),"--table",str(table),"--out",str(output)],check=True)
    got=np.fromfile(output,"<f4")
    if got.shape!=expected.shape or not np.isfinite(got).all():raise ValueError("wrong output")
    err=float(np.max(np.abs(expected-got)));cut=prior["cut"]
    swaps=int(((got>=cut)!=(expected>=cut)).sum())
    if err>2e-5 or swaps:raise ValueError(f"ranker parity {err} {swaps}")
    save(c.out/"summary.json",dict(version="public-question-map-71",sha=sha(binary),parameters=prior["sha"],
         source=sha(c.source/"summary.json"),rows=len(ids),cut=cut,max_error=err,changed=swaps,ask=int((got>=cut).sum()),
         semantics=sha(table),bank=bank.rules_hash,engine=sha("bin/DeckSearch.dll"),trial=True))
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=len(ids),requested=len(ids),workers=1))
    print("ASK",len(ids),err,swaps,sha(binary))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","source","recovered","observed","bank"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--generation",type=int,required=True)
    run(p.parse_args())
