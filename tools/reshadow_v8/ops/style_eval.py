"""Matched natural self-play diagnostics. TRAIN partition only. No fitting or labels."""
from pathlib import Path
from wave import sha, save, semantics, game_stream, V8RuleBank,load_v8_checkpoint, verify_rule_compatibility,inputs,direct
from open_league import summary,ci
from temporal_noise import TemporalNoise,perturb
import torch, json, argparse,time,numpy as np

class Probe:
    def __init__(self,net,n,mode,seed,sigma,temp):
        self.net=net.eval();self.temp=temp;self.sigma=sigma
        self.memory=torch.zeros((2*n,net.cfg.d_model),device="cuda")
        self.noise=TemporalNoise(mode,2*n,seed,"cuda")
        self.rng=torch.Generator(device="cuda").manual_seed(seed)
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        g,en,ac,ep,ap,q=inputs(head,slab,e,a,"cuda")
        key=2*q[:,0]+q[:,1]
        logits,m,_=direct(self.net,g,en,ac,ep,ap,self.memory[key])
        self.memory[key]=m
        eps=self.noise(key,q[:,4])
        z=((logits+self.sigma*perturb(ac,eps))/self.temp).masked_fill(ap,-1e4)
        prob=torch.softmax(z,-1)
        mix=.945*prob+.055*(~ap).float()/(~ap).sum(1,keepdim=True)
        u=torch.rand(len(head),1,device="cuda",generator=self.rng)
        act=(mix.cumsum(-1)<=u).sum(-1).minimum(q[:,3].long()-1)
        chosen=torch.where((q[:,0]&1)==q[:,1],act,logits.argmax(-1))
        return chosen.int().cpu().numpy()

def run(a):
    torch.set_num_threads(1)
    root=a.out;root.mkdir()
    bank=V8RuleBank.from_json(a.bank);table=root/"semantics.bin";semantics(table,bank)
    if a.count%272:raise ValueError("full training grid required")
    net,meta=load_v8_checkpoint(a.model,"cuda")
    verify_rule_compatibility(bank,None,ckpt_meta=meta)
    policy=Probe(net,a.count*2,a.mode,a.seed,a.sigma,a.temp)
    save(root/"design.json",dict(revision=sha("files.sha256"),left=sha(a.model),right=sha(a.model),
         mode=a.mode,sigma=a.sigma,temperature=a.temp,seed=a.seed,scope="diagnostic, training cells; no gradient",
         generation=a.generation,script=sha(__file__),noise=sha(Path(__file__).with_name("temporal_noise.py"))))
    def report(results,rows,done,total,elapsed,phase="eval"):
        x=results[results[:,0]!=-999];w=int((x[:,1]==x[:,0]%2).sum())
        d=int((x[:,1]==-2).sum());u=int((x[:,1]==-1).sum());y=done-w-d-u
        save(a.job/"public.json",dict(phase=phase,generation=a.generation,roots=done,requested=total,workers=a.workers,
                 games=done,steps=rows,wins=w,draws=d,unknown=u,losses=y))
        print("PROBE",phase,f"{done}/{total} {w}/{d}/{y}/{u} rows={rows} seconds={elapsed:.2f}",flush=True)
    outcome,timing=game_stream(root/"arena",bank,table,a.seed,a.count,a.lanes,a.workers,"research",policy,report)
    rows=sorted([json.loads(s) for s in (root/"arena/games.jsonl").open()],key=lambda g:g["id"])
    if [x["id"] for x in rows]!=list(range(2*a.count)):raise ValueError("missing crossover")
    pairs=[];cells=set();group={}
    for i in range(a.count):
        x,y=rows[2*i:2*i+2]
        if (x["lseat"],y["lseat"])!=(0,1) or any(x[k]!=y[k] for k in ("i","deck0","deck1","first","shuffle")):
            raise ValueError("seat/shuffle mismatch")
        cells.add((x["first"],x["deck0"],x["deck1"]))
        if x["known"] and y["known"]:pairs.append((x["score"]+y["score"])/2)
        for g in (x,y):group.setdefault(g["deck"+str(g["lseat"])],[]).append(g)
    if len(cells)!=272:raise ValueError("incomplete train grid")
    s=summary(rows)
    s.update(dict(deals=a.count,complete_deals=len(pairs),cells=len(cells),paired_score=float(np.mean(pairs)) if pairs else None,
                 paired_bootstrap_95=ci(pairs),by_deck={k:summary(rows) for k,rows in group.items()},timing=timing))
    save(root/"summary.json",s)
    report(outcome,timing["rows"],a.count*2,a.count*2,timing["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("model","bank","job","out"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--generation",type=int,required=True)
    p.add_argument("--count",type=int,default=544)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--lanes",type=int,default=160)
    p.add_argument("--mode",required=True)
    p.add_argument("--sigma",type=float,default=2.0)
    p.add_argument("--temp",type=float,default=1.15)
    run(p.parse_args())

