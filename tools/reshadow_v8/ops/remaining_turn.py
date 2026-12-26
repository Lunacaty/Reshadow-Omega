"""R52: anonymous fast continuation policy and next-opportunity query head.

The targets are the actually selected actions on ALL natural turns, and
whether this side won during *its next personal turn*.  The gate is a
sampling distribution only.  The real engine outcome alone validates a
program.  Neither illustrative decks nor the observer enter the model.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
import torch.nn.functional as F
from wave import save,sha,V8RuleBank,semantics,ROSTER
from program_student import CAPSULE
from finish_sequence import endings,anonymous
from terminal_navigator import read,pool,Prior,Bank,export

VER="remaining-turn-conditional-policy-1"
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
        gid=h[:,0];current=(win[gid]==h[:,1]+1)&(h[:,1]>0)
        action=z["actual"].astype(int)
        if np.any(action<0) or np.any(action>=na):raise ValueError("off-menu action")
        state=np.hstack((g[:,:15],pool(np.column_stack((x[:,:17],x[:,18:])),ne),
                         pool(y[:,:12],na),np.log1p(ne)[:,None],np.log1p(na)[:,None],
                         np.zeros((len(h),1),np.float32))).astype("f")
        assert state.shape[1]==144
        event=F.pad(anonymous(torch.from_numpy(y)),(0,2)).numpy()
        if event.shape[1]!=168:raise ValueError("wire")
        # Keep losing and winning continuations. R50 was an ending expert;
        # this inexpensive proposer is trained to model the entire exchange.
        pos=np.flatnonzero(h[:,1]>0)
        options=na[pos];home=na.cumsum()-na
        selected=np.repeat(h[:,1]>0,na)
        mains=(y[home,0]>=0)
        return dict(state=state,finished=current,selected=action[pos],index=pos,event=event[selected].astype('f2'),
                 size=options,first=gid,turn=h[:,1],main=mains,
                 proof=dict(g=generation,starts=s["deals"],seed=info["seed"],sha=s["teacher"]["file"],
                 games=len(owner),winners=int((win>0).sum()),rows=int(len(h)),events=len(pos),near=int(current.sum())))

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
        # At most 3.2 windows/game before accepted-plan suppression and
        # the deployment cap. No card- or deck-based calibration.
        ordered=np.sort(z[active])
        cut=float(ordered[max(0,len(ordered)-int(3.2*table.n))])
    st=gather(cut);st["threshold"]=cut
    ranks=[];batch=np.arange(len(table.size))
    for i in range(0,len(batch),384):
        x,y,m,move=table.moves(batch[i:i+384])
        _,q=model(x,y,m);ref=q.gather(1,move[:,None])
        ranks.append((q>ref).sum(1).cpu().numpy()+1)
    rank=np.concatenate(ranks)
    st.update(options=len(rank),covered_fraction=st["covered"]/max(st["eligible"],1),top1=float((rank==1).mean()),top3=float((rank<=3).mean()))
    return st

def run(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    spec=c.out/"semantics.bin";semantics(spec,bank)
    def beat(phase,done,steps):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=done,
             requested=14,steps=steps,snapshots=0))
    save(c.out/"protocol.json",dict(version=VER,split="train",source=sha(__file__),
         engine=sha("bin/DeckSearch.dll"),rules=bank.rules_hash,roster=ROSTER,seed=c.seed,
         fit=list(range(2,13)),calibrate=[13],diagnose=[14,15],steps=c.steps))
    groups=[]
    for lo,hi in [(2,13),(13,14),(14,16)]:
        parts=[]
        for i in range(lo,hi):
            record=samples(c.streams,i,bank)
            print("INPUT",record["proof"],flush=True);parts.append(record)
            beat("collect",i-1,0)
        groups.append(Bank(parts));del parts
    fit,cal,diag=groups
    data=[z for bankdata in groups for z in bankdata.proof]
    if len({r["seed"] for r in data})!=14:raise ValueError("repeated cohort")
    net=Prior().cuda()
    optimizer=torch.optim.AdamW(net.parameters(),lr=.0021,weight_decay=.012)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,T_max=c.steps,eta_min=.00024)
    rng=np.random.default_rng(c.seed)
    net.train()
    tw=torch.as_tensor(3.,device="cuda")
    for step in range(1,c.steps+1):
        j=torch.randint(len(fit.x),(640,),device='cuda')
        x,y,m,act=fit.moves(rng.integers(len(fit.size),size=304))
        _,policy=net(x,y,m)
        future=net.eligible(net.input(fit.x[j]).relu()).flatten()
        value=F.binary_cross_entropy_with_logits(future,fit.target[j],pos_weight=tw)
        action=F.cross_entropy(policy,act)
        objective=action+.77*value
        optimizer.zero_grad(set_to_none=True)
        objective.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),3.)
        optimizer.step();schedule.step()
        if step%200==0 or step==c.steps:
            print("FIT",step,float(value.detach()),float(action.detach()),flush=True)
            beat("learn",14,step)
    probe=describe(net,cal);verdict=describe(net,diag,probe["threshold"])
    eligible=bool(verdict["eligible"]>=150 and verdict["covered_fraction"]>.26 and
              verdict["top3"]>.66 and verdict["per_game"]<4.4 and np.isfinite(verdict["threshold"]))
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
    beat("done",14,c.steps)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","streams"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","steps"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
