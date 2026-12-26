"""Learn a small action prior and an entry gate for terminal-prefix search.

All inputs are anonymously encoded public legal menus and visible states.
The compact head is executed by a fork of the rules engine, without Python
callbacks.  The only target is reaching an actual game-winning terminal
before the player relinquishes control.  This is not a damage estimator.
"""
from pathlib import Path
import argparse,json,struct,os,time
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha,V8RuleBank,semantics,ROSTER
from program_student import CAPSULE
from finish_sequence import endings,anonymous

VER="terminal-navigator-v1"
HIDDEN=48
EVENTS=32
MAGIC=b"V8NAV001"
def read(p):return json.loads(p.read_text())

class Prior(nn.Module):
    def __init__(self):
        super().__init__()
        self.input=nn.Linear(144,HIDDEN)
        self.eligible=nn.Linear(HIDDEN,1)
        self.clue=nn.Linear(HIDDEN,EVENTS)
        self.embedding=nn.Linear(168,EVENTS)
        self.emit=nn.Linear(EVENTS,1)
    def forward(self,x,y,pad):
        latent=F.relu(self.input(x))
        event=F.relu(self.embedding(y)+self.clue(latent)[:,None,:])
        return self.eligible(latent).flatten(),self.emit(event).squeeze(-1).masked_fill(pad,-1.e4)

def pool(x,length):
    # No row numbers, ids, object slots, opponent identity, hidden cards or RNG.
    cum=np.r_[0,length.cumsum()[:-1]]
    mean=np.add.reduceat(x,cum,axis=0,dtype=np.float32)/length[:,None]
    hi=np.maximum.reduceat(x,cum,axis=0)
    return np.concatenate((mean,hi),1).astype('f')

def samples(root,generation,bank):
    p=root/f"g{generation:03}_collect_1"
    info=read(p/"protocol.json");s=read(p/"summary.json")
    if (info["split"]!="train" or info["plan"]!="collect" or info["solver"]!=0 or
         info["generation"]!=generation or info["policy"]!=CAPSULE or info["bank"]!=bank.rules_hash or
         not info["learn_live"] or s["incomplete"] or s["unknown"] or s["deals"]!=s["complete"] or
         sha(p/"playbook.npz")!=s["teacher"]["file"] or sha(p/"assignment.json")!=info["assignment"]):
        raise ValueError("requires sealed natural collection")
    owner=np.repeat(read(p/"assignment.json")["seat"],2)
    with np.load(p/"playbook.npz",allow_pickle=False) as z:
        h=z["h"].astype(int);y=z["y"];g=z["g"].astype("f")
        ne=h[:,2];na=h[:,3];x=z["x"]
        assert ne.min()>=1 and na.min()>=2 and len(y)==na.sum()
        win=endings(p,z["outcome"],owner)
        gid=h[:,0];current=win[gid]==h[:,1]
        action=z["actual"].astype(int)
        if np.any(action<0) or np.any(action>=na):raise ValueError("off-menu action")
        state=np.hstack((g[:,:15],pool(np.column_stack((x[:,:17],x[:,18:])),ne),
                         pool(y[:,:12],na),np.log1p(ne)[:,None],np.log1p(na)[:,None],
                         np.zeros((len(h),1),np.float32))).astype("f")
        assert state.shape[1]==144
        event=F.pad(anonymous(torch.from_numpy(y)),(0,2)).numpy()
        if event.shape[1]!=168:raise ValueError("wire")
        pos=np.flatnonzero(current)
        options=na[pos];home=na.cumsum()-na
        selected=np.repeat(current,na)
        # For fit only winning-turn menus need event labels. Keep all state
        # labels (also zeros) with their natural frequency for calibration.
        mains=(y[home,0]>=0)
        return dict(state=state,finished=current,selected=action[pos],index=pos,event=event[selected],
                 size=options,first=gid,turn=h[:,1],main=mains,
                 proof=dict(g=generation,starts=s["deals"],seed=info["seed"],sha=s["teacher"]["file"],
                 games=len(owner),winners=int((win>0).sum()),rows=int(len(h)),events=int(current.sum())))

class Bank:
    def __init__(self,parts):
        self.proof=[record["proof"] for record in parts]
        self.n=sum(v["games"] for v in self.proof)
        base=np.cumsum([0]+[len(p["state"]) for p in parts])
        offset=np.cumsum([0]+[v["games"] for v in self.proof])
        self.ids=np.concatenate([p["first"]+k for p,k in zip(parts,offset)])
        def array(k):return np.concatenate([v[k] for v in parts])
        self.main=array("main");self.turn=array("turn")
        self.x=torch.from_numpy(array("state")).cuda()
        self.y=torch.from_numpy(array("event")).cuda()
        self.target=torch.from_numpy(array("finished")).cuda().float()
        self.chosen=torch.from_numpy(array("selected")).cuda().long()
        self.source=torch.from_numpy(np.concatenate([p["index"]+k for p,k in zip(parts,base)])).cuda()
        self.size=array("size")
        self.sizes=torch.from_numpy(self.size).cuda().long()
        self.beg=self.sizes.cumsum(0)-self.sizes
    def moves(self,j):
        p=torch.as_tensor(j,dtype=torch.long,device="cuda")
        width=int(self.size[j].max())
        pos=torch.arange(width,device="cuda")[None]
        beyond=pos>=self.sizes[p,None]
        offsets=self.beg[p,None]+torch.minimum(pos,self.sizes[p,None]-1)
        return self.x[self.source[p]],self.y[offsets].float(),beyond,self.chosen[p]

@torch.no_grad()
def describe(model,table,cut=None):
    model.eval()
    gt=table.target.cpu().numpy()>0
    z=torch.cat([model.eligible(model.input(x).relu()).flatten() for x in table.x.split(1024)]).cpu().numpy()
    first=table.ids;active=table.main
    def gather(threshold):
        idx=(z>=threshold)&active
        valid=idx & gt
        starts=np.unique(first[active & gt])
        covered=np.unique(first[valid])
        early=np.flatnonzero(active & gt)
        firstpos=early[np.unique(first[early],return_index=True)[1]]
        return dict(games=table.n,eligible=len(starts),covered=len(covered),first=int(idx[firstpos].sum()),
            queries=int(idx.sum()),per_game=float(idx.sum()/table.n))
    if cut is None:
        # At most 2.4 windows/game before accepted-plan suppression and
        # the deployment cap. No card- or deck-based calibration.
        ordered=np.sort(z[active])
        cut=float(ordered[max(0,len(ordered)-int(2.4*table.n))])
    st=gather(cut);st["threshold"]=cut
    ranks=[];batch=np.arange(len(table.size))
    for i in range(0,len(batch),384):
        x,y,m,move=table.moves(batch[i:i+384])
        _,q=model(x,y,m);ref=q.gather(1,move[:,None])
        ranks.append((q>ref).sum(1).cpu().numpy()+1)
    rank=np.concatenate(ranks)
    st.update(options=len(rank),top1=float((rank==1).mean()),top3=float((rank<=3).mean()))
    return st

@torch.no_grad()
def export(net,cut,spec,folder):
    out=folder/"prior.bin"
    with out.open("xb") as f:
        f.write(MAGIC);f.write(struct.pack("<f",cut))
        f.write(bytes.fromhex(sha(spec)))
        for w in net.parameters():f.write(w.detach().cpu().contiguous().numpy().astype("<f4").tobytes())
        # Tiny numerical fixture (pre-action public tensors only), checked
        # on load in the inference runtime. Not used as inference examples.
        rng=np.random.default_rng(872827)
        x=rng.normal(size=(5,144)).astype('f');y=rng.normal(size=(5,3,168)).astype('f')
        a,b=net(torch.from_numpy(x).cuda(),torch.from_numpy(y).cuda(),
                torch.zeros((5,3),device="cuda",dtype=torch.bool))
        for v in (x,y,a.cpu().numpy(),b.cpu().numpy()):f.write(v.astype("<f4").tobytes())
    return sha(out)

def run(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    spec=c.out/"semantics.bin";semantics(spec,bank)
    def beat(phase,done,steps):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=done,
             requested=12,steps=steps,snapshots=0))
    save(c.out/"protocol.json",dict(version=VER,split="train",source=sha(__file__),
         engine=sha("bin/DeckSearch.dll"),rules=bank.rules_hash,roster=ROSTER,seed=c.seed,
         fit=list(range(2,11)),calibrate=[11],diagnose=[12,13],steps=c.steps))
    groups=[]
    for lo,hi in [(2,11),(11,12),(12,14)]:
        parts=[]
        for i in range(lo,hi):
            record=samples(c.streams,i,bank)
            print("INPUT",record["proof"],flush=True);parts.append(record)
            beat("collect",i-1,0)
        groups.append(Bank(parts));del parts
    fit,cal,diag=groups
    data=[z for bankdata in groups for z in bankdata.proof]
    if len({r["seed"] for r in data})!=12:raise ValueError("repeated cohort")
    net=Prior().cuda()
    optimizer=torch.optim.AdamW(net.parameters(),lr=.0021,weight_decay=.012)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,T_max=c.steps,eta_min=.00024)
    rng=np.random.default_rng(c.seed)
    net.train()
    tw=torch.as_tensor(6.,device="cuda")
    for step in range(1,c.steps+1):
        j=torch.randint(len(fit.x),(640,),device='cuda')
        x,y,m,act=fit.moves(rng.integers(len(fit.size),size=176))
        _,policy=net(x,y,m)
        future=net.eligible(net.input(fit.x[j]).relu()).flatten()
        value=F.binary_cross_entropy_with_logits(future,fit.target[j],pos_weight=tw)
        action=F.cross_entropy(policy,act)
        objective=action+1.12*value
        optimizer.zero_grad(set_to_none=True)
        objective.backward()
        nn.utils.clip_grad_norm_(net.parameters(),3.)
        optimizer.step();schedule.step()
        if step%200==0 or step==c.steps:
            print("FIT",step,float(value.detach()),float(action.detach()),flush=True)
            beat("learn",12,step)
    probe=describe(net,cal);verdict=describe(net,diag,probe["threshold"])
    eligible=bool(verdict["eligible"]>=150 and verdict["first"]>.39*verdict["eligible"] and
              verdict["top3"]>.70 and verdict["per_game"]<3.4 and np.isfinite(verdict["threshold"]))
    print("CALIBRATE",probe,"DIAG",verdict,"ELIGIBLE",eligible,flush=True)
    binary=export(net,probe["threshold"],spec,c.out)
    ck=dict(format=VER,code=sha(__file__),model=net.cpu().state_dict(),bank=bank.rules_hash,
            optimizer=optimizer.state_dict(),schedule=schedule.state_dict(),step=c.steps,
            calibration=probe,diagnostic=verdict,trial=eligible,wire=binary)
    torch.save(ck,c.out/"prior.pt")
    save(c.out/"summary.json",dict(deals=sum(w["starts"] for w in data),
        rows=sum(w["rows"] for w in data),events=sum(w["events"] for w in data),
        training=sum(w["events"] for w in fit.proof),records=data,calibration=probe,diagnostic=verdict,
        trial=eligible,binary=binary,sha=sha(c.out/"prior.pt"),steps=c.steps))
    beat("done",12,c.steps)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","streams"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
