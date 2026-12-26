"""Time-conditioned public policies and delayed-use labels from C1 training arms.

Labels follow *all* visible hand subjects across the recorded future, until
the object leaves the hand or changes form. A spent or transformed object
doesn't stand for a freshly drawn copy. Numeric identities are used only to
join the teacher's own public snapshots. The exported policy receives no
identity, position, future observation, score, seat or external advice.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from wave import V8RuleBank, save, semantics, sha
from program_student import CAPSULE

VERSION = "public-time-policy-60"
H = 64
TERMS = 6
# Outcome conditioning: terminal in this own turn, in +1, in +2, win
# later/other, loss by the next reply, other loss or tie. The base policy
# is fitted on every choice irrespective of the outcome.
def read(p):
    return json.loads(p.read_text())

def targets(path, owner, h, y, taken, score):
    rows = [[] for _ in owner]
    last = [None] * len(owner)
    with gzip.open(path/"arena/private_steps.jsonl.gz") as f:
        for r in map(json.loads, f):
            if "stamp" in r:
                s = r["stamp"]
                g = 2*s["i"] + s["lseat"]
                last[g] = (s["seat"], s["turn"], s["kind"], r["terminal"], s["step"]+1)
                if s["seat"] == owner[g]:
                    rows[g].append(s)
            elif r.get("prompt") and r["prompt"] != "Mulligan":
                g = r["game"]
                if last[g] and last[g][4] == r["step"] and last[g][0] == r["seat"]:
                    last[g] = (*last[g][:3], True, r["step"])
    size = h[:, 3]
    off = size.cumsum() - size
    pos = [[] for _ in owner]
    for ix in np.flatnonzero(y[off, 0] >= 0):
        pos[h[ix, 0]].append(ix)
    future = np.full(len(y), -100, dtype="i2")
    at = np.full(len(owner), -100, dtype="i4")
    loss = at.copy()
    slot = np.rint(32*y[:, 12]).astype("i4")
    for g, group in enumerate(rows):
        cursor = len(pos[g])
        if not group:
            if cursor: raise ValueError("no real decisions")
            continue
        end = last[g]
        if score[g] == 1 and end[0] == owner[g] and end[2] != "EndTurn" and end[3]:
            at[g] = end[1]
        if score[g] == -1:
            loss[g] = group[-1]["turn"]
        # Only subsequent use in an uninterrupted visible hand counts.
        # The action currently chosen is excluded from this auxiliary task.
        next_use = {}
        for s in reversed(group):
            hand = [(a, b) for a, b, _ in s.get("hand", ())]
            spent = set(s.get("mats") or ())
            spent.add(s.get("src"))
            t = s["turn"]
            if s["legal"] > 1:
                cursor -= 1
                if cursor < 0: raise ValueError(("missing main", g))
                k = pos[g][cursor]
                if (h[k, 1], size[k], taken[k]) != (t, s["legal"], s["picked"]):
                    raise ValueError(("unmatched recorded decision", g, k, cursor))
                j = int(off[k])
                if 0 < slot[j+taken[k]] <= len(hand) and hand[slot[j+taken[k]]-1][0] != s.get("src"):
                    raise ValueError("visible subject mismatch")
                for m in range(j, j+size[k]):
                    if 0 < slot[m] <= len(hand):
                        key = hand[slot[m]-1]
                        if key[0] in spent: continue
                        future[m] = min(2, next_use[key]-t) if key in next_use else 3
            next_use = {key: t if key[0] in spent else next_use[key]
                        for key in hand if key[0] in spent or key in next_use}
        if cursor: raise ValueError(("unconsumed decisions", g, cursor))
    gid, turn = h[:,0], h[:,1]
    ahead = at[gid]-turn
    danger = loss[gid]-turn
    terms = np.where((ahead >= 0) & (ahead < 3), ahead,
              np.where(score[gid] == 1, 3, np.where(danger == 0, 4, 5)))
    return terms.astype("i4"), future

def source(root, generation, bank):
    d = root/f"g{generation:03}_collect_1"
    p, s = read(d/"protocol.json"), read(d/"summary.json")
    if (p["split"] != "train" or p["plan"] != "collect" or p["solver"] != 0 or
        p["generation"] != generation or p["policy"] != CAPSULE or
        p["bank"] != bank.rules_hash or not p["learn_live"] or
        s["incomplete"] or s["unknown"] or s["deals"] != s["complete"] or
        sha(d/"assignment.json") != p["assignment"] or sha(d/"playbook.npz") != s["teacher"]["file"] or
        sha(d/"arena/games.jsonl") != s["receipt"]):
        raise ValueError("requires a sealed C1 training collection")
    owner = np.repeat(read(d/"assignment.json")["seat"], 2)
    with np.load(d/"playbook.npz", allow_pickle=False) as f:
        h, g, x, y = (f[k] for k in ("h","g","x","y"))
        taken, outcome = f["actual"], f["outcome"]
    ne, na = h[:, 2], h[:, 3]
    if (ne.min()<1 or na.min()<2 or len(x)!=ne.sum() or len(y)!=na.sum() or
            np.any(taken<0) or np.any(taken>=na) or np.any(h[:,1]<1)):
        raise ValueError("wire or legality")
    term, later = targets(d, owner, h, y, taken, outcome)
    # Anonymous action and entity channels. Slot indices and material hashes
    # are discarded before batching, as in the C# evaluator.
    entities = np.concatenate((x[:,:17],x[:,18:]),axis=1)
    event = np.concatenate((y[:,:12],y[:,15:33],y[:,34:85],y[:,86:137],y[:,138:]),axis=1)
    if event.shape[1] != 166 or entities.shape[1]!=51: raise ValueError("features")
    stats = dict(g=generation,seed=p["seed"],games=len(owner),starts=s["complete"],rows=len(h),
                 digest=s["teacher"]["file"],receipt=s["receipt"],trace=sha(d/"arena/private_steps.jsonl.gz"),
                 terms=np.bincount(term,minlength=6).tolist(),delayed=np.bincount(later[later>=0],minlength=4).tolist())
    print("INPUT",generation,len(h),stats["terms"],stats["delayed"],flush=True)
    return (g[:,:15].copy(), entities, event, ne, na, taken, term, later, stats)

class Batch:
    def __init__(self, records):
        self.stats = [r[-1] for r in records]
        def cat(i):
            return torch.from_numpy(np.concatenate([r[i] for r in records])).cuda()
        self.g,self.x,self.y = [cat(i) for i in range(3)]
        self.ne,self.na,self.take,self.term = [cat(i).long() for i in range(3,7)]
        self.later = cat(7)
        self.sx = self.ne.cumsum(0)-self.ne
        self.sy = self.na.cumsum(0)-self.na
        self.num = len(self.g)
        self.size = np.concatenate([r[4] for r in records])
        self.ent = np.concatenate([r[3] for r in records])
        self.order = np.argsort(np.maximum(self.ent,self.size),kind="stable")
    def get(self, index):
        a = int(self.size[index].max())
        e = int(self.ent[index].max())
        j = torch.as_tensor(index,dtype=torch.long,device="cuda")
        ix,iy = torch.arange(e,device="cuda"),torch.arange(a,device="cuda")
        ep = ix[None,:] >= self.ne[j,None]
        pad = iy[None,:] >= self.na[j,None]
        rx = (self.sx[j,None]+ix[None,:]).masked_fill(ep,0)
        ry = (self.sy[j,None]+iy[None,:]).masked_fill(pad,0)
        return (self.g[j].float(), self.x[rx].float(), self.y[ry].float(), ep, pad,
                self.take[j], self.term[j], self.later[ry].long().masked_fill(pad,-100))

class TimePolicy(nn.Module):
    def __init__(self):
        super().__init__()
        self.entity = nn.Linear(51,32)
        self.scene = nn.Linear(105,H)
        self.context = nn.Linear(H,H)
        self.query = nn.Linear(H,TERMS)
        self.action = nn.Linear(166,H)
        self.combine = nn.Linear(H,H)
        self.project = nn.Linear(H,H)
        self.head = nn.Linear(H,1+TERMS+4)
    @staticmethod
    def pool(v,mask):
        n = (~mask).sum(dim=1,keepdim=True).float()
        return (v.masked_fill(mask[:,:,None],0.).sum(1)/n, v.masked_fill(mask[:,:,None],-1.e4).amax(1),torch.log1p(n))
    def forward(self,g,x,y,ep,pad):
        ex = self.entity(x).relu()
        avg,top,ec = self.pool(ex,ep)
        am,at,ac = self.pool(y[:,:,:12],pad)
        f = torch.cat((g,avg,top,am,at,ec,ac),1)
        scene = self.context(self.scene(f).relu()).relu()
        # Three independent readouts share an anonymous action in context.
        z = (self.action(y) + self.project(scene)[:,None,:]).relu()
        raw = self.head(self.combine(z).relu())
        base = raw[:,:,0]
        conditioned = base[:,:,None] + raw[:,:,1:1+TERMS]
        return self.query(scene), base.masked_fill(pad,-1.e4), conditioned.masked_fill(pad[:,:,None],-1.e4), raw[:,:,1+TERMS:]

@torch.no_grad()
def evaluate(net, data, cut=None):
    net.eval()
    rows, extra = [], []
    for start in range(0,data.num,384):
        idx=data.order[start:start+384]
        g,x,y,ep,pad,t,k,later=data.get(idx)
        q,base,allpol,use=net(g,x,y,ep,pad)
        row=torch.arange(len(k),device="cuda")
        active=allpol[row,:,k]
        # Query threshold uses only the probability of a future win or
        # loss on the reply. No terminal labels enter the simulated actor.
        prob=q.softmax(1)
        h=prob[:,1]+prob[:,2]+prob[:,4]
        rows.append(torch.stack((k.float(), h, (base.argmax(1)==t).float(),
                     (active.argmax(1)==t).float(),F.cross_entropy(base,t,reduction="none"),
                     F.cross_entropy(active,t,reduction="none"), (y[:,0,0]>=0).float()),1))
        mask=later>=0
        d=use[mask].softmax(-1)
        extra.append(torch.stack((d[:,1]+d[:,2],((later[mask]==1)|(later[mask]==2)).float()),1))
    k,h,p,r,b,c,m=torch.cat(rows).cpu().numpy().T
    a,v=torch.cat(extra).cpu().numpy().T
    select=m>0
    if cut is None: cut=float(np.quantile(h[select],.71))
    hot=select & (h>=cut)
    window=(k==1)|(k==2)|(k==4)
    def mean(where,val):
        return float(val[where].mean()) if where.any() else 0.
    return dict(rows=len(k),threshold=cut,hot=int(hot.sum()),query=float(window[hot].mean()),
                freq=float(window[select].mean()),plain=float(p.mean()),given=float(r.mean()),
                plain_ce=float(b.mean()),given_ce=float(c.mean()),across=int(len(a)),
                later=float(v.mean()),later_top=float(v[a>=np.quantile(a,.90)].mean()),
                # Upper limits with the actual horizon supplied for diagnosis.
                # They are not a comparison of playing strength.
                by_time=[dict(num=int((k==i).sum()),base=mean(k==i,p),conditional=mean(k==i,r))
                         for i in range(TERMS)])

@torch.no_grad()
def binary(net,out,tab,rng,cut):
    # Write one ragged-menu witness. The native loader verifies every
    # unmasked output, including all temporal interventions.
    net=net.eval().cpu()
    with out.open("xb") as f:
        def dump(x):
            if torch.is_tensor(x): x=x.detach().cpu().numpy()
            f.write(np.asarray(x,dtype="<f4").tobytes(order="C"))
        f.write(b"V8TMP060")
        f.write(hashlib.sha256(tab.read_bytes()).digest())
        dump(cut)
        for layer in (net.entity,net.scene,net.context,net.query,net.action,net.combine,net.project,net.head):
            dump(layer.weight);dump(layer.bias)
        g,x,y=(torch.from_numpy(rng.uniform(-.25,.8,size=shape).astype("f"))
                   for shape in [(1,15),(1,7,51),(1,5,166)])
        q,b,t,v=net(g,x,y,torch.zeros((1,7),dtype=torch.bool),torch.zeros((1,5),dtype=torch.bool))
        for val in (g,x,y,q,b,t,v):dump(val)

def run(c):
    torch.set_num_threads(1)
    torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    bank=V8RuleBank.from_json(c.bank)
    c.out.mkdir()
    tab=c.out/"semantics.bin"
    semantics(tab,bank)
    save(c.out/"protocol.json",dict(version=VERSION,seed=c.seed,source=sha(__file__),
        bank=bank.rules_hash,steps=c.steps,fit=list(range(2,18)),calibration=[18],
        diagnostic=[19,20],term_classes=TERMS,objective="conditional CE + unguided CE + actual terminal distribution + next use if unspent",
        threshold="71st percentile of forecast on main calibration decisions",
        admission="unconditioned accuracy >= .72, query enrichment > .04, conditional CE lower, upper decile later probability improves by .04 on both validation groups"))
    records=[]
    for i in range(2,21):
        records.append(source(c.streams,i,bank))
        save(c.job/"public.json",dict(phase="collect",generation=c.generation,roots=i-1,requested=19,steps=0))
    if len(set(q[-1]["seed"] for q in records))!=len(records):
        raise ValueError("non-disjoint splits")
    fit,cal,diag=Batch(records[:16]),Batch(records[16:17]),Batch(records[17:])
    del records
    net=TimePolicy().cuda()
    optimizer=torch.optim.AdamW(net.parameters(),lr=.0027,weight_decay=.013)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,T_max=c.steps,eta_min=.00017)
    # Bucket by the larger set size. Every decision has equal chance;
    # no rows or long menus are discarded.
    labels=np.maximum(fit.size,fit.ent)
    bins=np.searchsorted([8,12,16,24,40,64],labels)
    pools=[np.flatnonzero(bins==i) for i in range(bins.max()+1)]
    running=torch.zeros(5,device='cuda')
    n=0
    for i in range(1,c.steps+1):
        which=bins[rng.integers(fit.num)]
        pool=pools[which]
        batch=rng.choice(pool,size=448 if which<5 else 224)
        g,x,y,ep,pad,t,k,later=fit.get(batch)
        q,b,conditional,use=net(g,x,y,ep,pad)
        pi=conditional[torch.arange(len(t),device="cuda"),:,k]
        behavior=F.cross_entropy(b,t)
        task=F.cross_entropy(pi,t)
        query=F.cross_entropy(q,k)
        revisit=F.cross_entropy(use.flatten(0,1),later.flatten(),ignore_index=-100,
                    reduction="sum")/(later!=-100).sum().clamp_min(1)
        loss=behavior + task + .82*query + .48*revisit
        optimizer.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),4.)
        optimizer.step();schedule.step()
        running+=torch.stack((behavior,task,query,revisit,loss)).detach();n+=1
        if i%300==0 or i==c.steps:
            print("TRAIN",i,(running/n).cpu().numpy().round(4).tolist(),flush=True)
            running.zero_();n=0
            save(c.job/"public.json",dict(generation=c.generation,phase="fit",roots=19,requested=19,steps=i))
    q=evaluate(net,cal)
    r=evaluate(net,diag,q["threshold"])
    ck=c.out/"policy.pt"; restart=c.out/"restart.pt"
    torch.save(dict(model=net.state_dict(),version=VERSION,bank=bank.rules_hash,cut=q["threshold"]),ck)
    torch.save(dict(model=net.state_dict(),optimizer=optimizer.state_dict(),scheduler=schedule.state_dict(),
               seed=c.seed,rng=rng.bit_generator.state,cuda=torch.cuda.get_rng_state(),steps=c.steps),restart)
    export=c.out/"time.bin"
    binary(net,export,tab,rng,q["threshold"])
    trial=all(k["plain"]>=.72 and k["query"]>k["freq"]+.04 and k["given_ce"]<k["plain_ce"]
              and k["later_top"]>k["later"]+.04 for k in (q,r))
    summary=dict(trial=trial,version=VERSION,sha=sha(ck),restart=sha(restart),binary=sha(export),
            bank=bank.rules_hash,semantics=sha(tab),steps=c.steps,training=fit.num,calibration=q,diagnostic=r,
            source=sha(__file__),records=fit.stats+cal.stats+diag.stats,parameters=sum(p.numel() for p in net.parameters()))
    save(c.out/"summary.json",summary)
    print("SEALED",trial,q,r,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=19,requested=19,steps=c.steps))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","streams","bank"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","steps","generation"):
        p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
