"""On-policy terminal actor/value learner with a causal history baseline; CPU only, no teachers."""
import argparse, collections, gzip, hashlib, json, math, os, sys
from pathlib import Path
import torch
from torch import nn
import torch.nn.functional as F
import omega_core as core
from export_random_genesis import rule_projection, json_bytes
from v6a_train_once import decode,view
def ck(test,msg):
    if not test: raise ValueError(msg)
def digest(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for chunk in iter(lambda:f.read(1<<20),b""):h.update(chunk)
    return h.hexdigest()
def js(p):return json.loads(Path(p).read_bytes())
def emit(p,x):Path(p).write_bytes((json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def runtime():
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
def model(bank,dim,layers):
    m=core.ReshadowOmegaModel(bank,dim,4,layers,5).eval()
    # This old, nonpersistent rule-name heuristic would otherwise silently reappear after loading.
    m.card_threat.zero_();return m
class FighterAux(nn.Module):
    def __init__(self,dim):
        super().__init__();self.memory=nn.GRUCell(24,32)
        self.baseline=nn.Sequential(nn.Linear(40,32),nn.SiLU(),nn.Linear(32,1),nn.Tanh())
        self.q=nn.Sequential(nn.Linear(dim,dim),nn.SiLU(),nn.Linear(dim,1),nn.Tanh())
    def causal_value(self,features,kinds):
        # Value prediction precedes the chosen action. Only the *next* prefix gets its kind.
        state=torch.zeros(1,32);out=[]
        for feat,kind in zip(features,kinds):
            out.append(self.baseline(torch.cat((state,feat.view(1,8)),1)).view(()))
            ev=torch.cat((feat,F.one_hot(torch.tensor(kind),16).float())).view(1,24)
            state=self.memory(ev,state)
        return torch.stack(out)
def optimizer(m,a):return torch.optim.Adam([*m.parameters(),*a.parameters()],lr=0.0003,eps=1e-5)
def bucket(text):
    # Fixed 16-bit archive, no card-/deck-specific policies. Collisions pool evidence.
    h=2166136261
    for b in text.encode("ascii"):h=((h^b)*16777619)&0xffffffff
    return str(h&65535)
def u(stat):
    n,w=stat;aa=1+w;bb=1+n-w
    return math.sqrt(aa*bb/((aa+bb)**2*(aa+bb+1)))+.25/math.sqrt(n+1)
def signature(inputs,b,deck,turn,n):
    ci,pad,ent=inputs[0][0],inputs[1][0],inputs[2][0]
    my=int((ent[:,0]==6).sum());foe=int((ent[:,0]==7).sum())
    # Board count in the compact wire can truncate on overfull state; reject instead of guessing.
    ctx=f"{deck}:{min(5,turn//2)}:{min(5,b['pp']//2)}:{min(4,b['combo'])}:{min(4,len(b['hand'])//2)}:{min(3,my)}:{min(3,foe)}"
    def card(slot):return int(ci[slot]) if slot<len(ci) and not pad[slot] else -1
    k,src,dst,af=inputs[6][0],inputs[7][0],inputs[8][0],inputs[9][0]
    return [f"{ctx}|{int(k[i])}:{card(int(src[i]))}:{card(int(dst[i]))}:{sum(int(y).bit_count() for y in af[i,24:27])}" for i in range(n)]
def init(a):
    runtime();torch.manual_seed(a.seed);raw=Path(a.bank)
    ck(digest(raw)==a.bank_sha,"rule bank pin")
    out=Path(a.out);out.mkdir(exist_ok=False);bank=rule_projection(js(raw),"ordered");(out/"rules.json").write_bytes(json_bytes(bank))
    m=model(bank,a.dim,a.layers);aux=FighterAux(a.dim);opt=optimizer(m,aux)
    torch.save(m.state_dict(),out/"network.pt");torch.save({"schema":"fighter-trainer-v1","step":0,"aux":aux.state_dict(),"opt":opt.state_dict()},out/"trainer.pt")
    with torch.no_grad():m.export_rnet(str(out/"network.rnet"))
    emit(out/"archive.json",{});emit(out/"metrics.json",{"schema":"fighter-genesis-v1","parents":[],"trajectories":[],"teacher":False,"optimizerSteps":0,"seed":a.seed,"profile":[a.dim,4,a.layers],"cardThreatSum":float(m.card_threat.sum()),"ruleSha":digest(out/"rules.json")})
def train(a):
    runtime();torch.manual_seed(a.seed);out=Path(a.out);out.mkdir(exist_ok=False)
    prev=Path(a.parent);mta=js(a.collect);ck(digest(a.data)==mta["dataSha"] and mta["actorSha"]==digest(prev/"network.rnet") and mta["archiveSha"]==digest(prev/"archive.json"),"collector/input pins")
    bank=js(a.bank);vocab={c["cardId"]:c["index"] for c in bank["cards"]};m=model(bank,a.dim,a.layers);m.load_state_dict(torch.load(prev/"network.pt",weights_only=True,map_location="cpu"),strict=True)
    aux=FighterAux(a.dim);snap=torch.load(prev/"trainer.pt",map_location="cpu",weights_only=True);ck(snap["schema"]=="fighter-trainer-v1" and snap["step"]==a.generation-1,"wrong trainer generation")
    aux.load_state_dict(snap["aux"],strict=True);opt=optimizer(m,aux);opt.load_state_dict(snap["opt"])
    previous_policy=m.pol_out.weight.detach().clone();previous_value=m.wdl_out.weight.detach().clone();archive=js(prev/"archive.json");newstats={k:list(v) for k,v in archive.items()}
    allrows=[];grouped=collections.defaultdict(list);winners=[];turnspans=[];deckwins=[];valid_seeds=[];frozen_seen=0;lossmem=0.
    with gzip.open(a.data,"rb") as f:
        while True:
            line=f.readline(50_000_001)
            if not line:break
            ck(len(line)<=50_000_000,"oversized episode")
            g=json.loads(line);ck(set(g)=={"schema","seed","first","decks","winner","promptCount","complete","actorSha","archiveSha","rows"} and g["schema"]=="fighter-selfplay-v1" and g["complete"] is True and g["winner"] in (0,1,-2),"bad complete episode")
            e=len(valid_seeds);valid_seeds.append(g["seed"]);ck(e<len(mta["seeds"]) and valid_seeds[-1]==mta["seeds"][e] and g["decks"]==[e%2,1-e%2] and g["actorSha"]==mta["actorSha"] and g["archiveSha"]==mta["archiveSha"],"wrong actor/deck/seed")
            ck(len(g["rows"])+g["promptCount"]<=900,"episode width");by_seat=[[],[]];winners.append(g["winner"]);deckwins.append(-1 if g["winner"]==-2 else g["decks"][g["winner"]])
            for ordinal,r in enumerate(g["rows"],1):
                ck(set(r)=={"ordinal","seat","turn","deck","index","legalCount","logQ","priorChosen","signatures","nativeChosen","before","input"},"unknown row fields")
                seat=r["seat"];ix=r["index"];n=r["legalCount"];b=r["before"];view(b,vocab)
                ck(ordinal==r["ordinal"] and seat in (0,1) and b["actor"]==seat and r["deck"]==g["decks"][seat] and r["turn"]>0,"step binding")
                ins,_=decode(r["input"],n,ix,b,vocab);sg=signature(ins,b,r["deck"],r["turn"],n)
                ck(sg==r["signatures"],"uncertainty key mismatch")
                bins=[bucket(k) for k in sg];us=[u(archive.get(k,(0.,0.))) for k in bins];prior=us[ix]/sum(us);ck(abs(prior-r["priorChosen"])<1e-9,"frozen exploration probability")
                y=0 if g["winner"]==-2 else 1 if g["winner"]==seat else -1
                row={"ins":ins,"index":ix,"n":n,"prior":prior,"qLog":r["logQ"],"logit":r["nativeChosen"],"target":y,"kind":int(ins[6][0,ix]),"sfeat":ins[2][0,0,[3,4,5,6,12,18,1,2]],"sig":bins[ix],"turn":r["turn"]}
                frozen_seen+=bins[ix] in archive;by_seat[seat].append(row);allrows.append(row);grouped[ins[6].shape[1]].append(row)
            for seat,rr in enumerate(by_seat):
                ck(len(rr)>0,"missing seat");probs=(rr[0]["target"]+1)/2
                for key in {r["sig"] for r in rr}:
                    st=newstats.setdefault(key,[0,0.]);st[0]+=1;st[1]+=probs
                # Terminal return is used across ALL prior own turns; no resource-event bonuses.
                turnspans.append(max(x["turn"] for x in rr)-min(x["turn"] for x in rr))
                pv=aux.causal_value([x["sfeat"] for x in rr],[x["kind"] for x in rr])
                for j,row in enumerate(rr):row["mem"]=float(pv[j].detach())
                # One BPTT per seat; fixed scaling below, not inverse per realized episode length.
                q=F.smooth_l1_loss(pv,torch.full_like(pv,float(rr[0]["target"])),reduction="sum")
                lossmem+=float(q.detach());(.15*q).backward()
    ck(valid_seeds==mta["seeds"] and len(newstats)<=100000 and min(turnspans)>=1,"missing/short/foreign episode")
    N=len(allrows);tot=collections.Counter();par=0.;qerr=0.;taps={}
    hook=m.pol_hid.register_forward_pre_hook(lambda _,ins:taps.update(joint=ins[0]))
    try:
        for width,rr in grouped.items():
            for pos in range(0,len(rr),16):
                batch=rr[pos:pos+16];x=[torch.cat([r["ins"][j] for r in batch]) for j in range(11)]
                lo,wdl,p,*_=m(*x,training_mode=False,compute_aux=False);idx=torch.tensor([r["index"] for r in batch]);sel=torch.arange(len(batch));pol=torch.softmax(lo,dim=1);chosen=lo[sel,idx]
                par=max(par,float((chosen.detach()-torch.tensor([r["logit"] for r in batch])).abs().max()))
                qsel=.8*pol[sel,idx]+.2*torch.tensor([r["prior"] for r in batch]);lq=qsel.log();qerr=max(qerr,float((lq.detach()-torch.tensor([r["qLog"] for r in batch])).abs().max()))
                ck(par<.003 and qerr<.002,"native/behavior likelihood drift")
                target=torch.tensor([r["target"] for r in batch],dtype=torch.float32);base=(p[:,2]-p[:,0]).detach();mem=torch.tensor([r["mem"] for r in batch])
                adv=(target-.5*base-.5*mem).detach()
                pg=-(adv*lq).sum(); wloss=F.cross_entropy(wdl,(target.long()+1),reduction="sum")
                branch=aux.q(taps["joint"][sel,idx]).squeeze(-1)
                qloss=F.smooth_l1_loss(branch,target,reduction="sum")
                loss=pg+.35*wloss+.25*qloss
                ck(torch.isfinite(loss).item(),"nonfinite");loss.backward()
                for k,v in (("actor",pg),("wdl",wloss),("branch",qloss)):tot[k]+=float(v.detach())
    finally:hook.remove()
    params=[*m.parameters(),*aux.parameters()]
    for z in params:
        if z.grad is not None:z.grad.div_(N)
    def grad(mod):return math.sqrt(sum(float(v.grad.detach().double().square().sum()) for v in mod.parameters() if v.grad is not None))
    norms={k:grad(v) for k,v in (("policy",m.pol_out),("value",m.wdl_out),("causalMemory",aux.memory),("actionReturn",aux.q))}
    ck(all(math.isfinite(x) and x>0 for x in norms.values()),"missing branch gradient")
    torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True);opt.step()
    ck(not torch.equal(previous_policy,m.pol_out.weight) and not torch.equal(previous_value,m.wdl_out.weight) and not m.card_threat.any(),"policy/value did not change")
    torch.save(m.state_dict(),out/"network.pt");torch.save({"schema":"fighter-trainer-v1","step":a.generation,"aux":aux.state_dict(),"opt":opt.state_dict()},out/"trainer.pt")
    with torch.no_grad():m.export_rnet(str(out/"network.rnet"))
    emit(out/"archive.json",newstats);emit(out/"metrics.json",{"schema":"fighter-update-v1","generation":a.generation,"optimizerSteps":1,"totalSteps":a.generation,"gradients":norms,"episodes":len(valid_seeds),"seeds":valid_seeds,"actorDeckWins":[deckwins.count(i) for i in (0,1)],"draws":deckwins.count(-1),"rows":N,"turnSpanPerSeat":turnspans,"lossPerRow":{**{k:v/N for k,v in tot.items()},"causalValue":lossmem/N},"archiveEntriesBefore":len(archive),"archiveEntriesAfter":len(newstats),"rowsWithPriorVisits":frozen_seen,"maxNativeChosenError":par,"maxLogBehaviorError":qerr,"cardThreatSum":float(m.card_threat.sum()),"dataSha":mta["dataSha"],"parentPt":digest(prev/"network.pt"),"parentNative":mta["actorSha"],"parentTrainer":digest(prev/"trainer.pt"),"skillClaim":False})
def main():
    p=argparse.ArgumentParser();p.add_argument("command",choices=["init","train"]);p.add_argument("--out",required=True);p.add_argument("--bank",required=True);p.add_argument("--bank-sha");p.add_argument("--dim",required=True,type=int,choices=[32,64]);p.add_argument("--layers",required=True,type=int,choices=[1,2]);p.add_argument("--seed",required=True,type=int);p.add_argument("--data");p.add_argument("--collect");p.add_argument("--parent");p.add_argument("--generation",type=int)
    a=p.parse_args();(init if a.command=="init" else train)(a)
if __name__=="__main__":main()
