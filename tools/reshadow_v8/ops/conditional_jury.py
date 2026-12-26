"""R135. Contrast an alternative first move and whether to reopen
the whole plan on a later public reply. All four projected continuations
are settled to terminal; exactly one policy handle crosses to live play.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from wave import V8RuleBank,game_stream,save,sha,semantics,inputs,direct
from open_league import ci
from finish_sequence import decode
from suffix_free import Pilot
from proof_market import Proof,context,score,embed
def read(p):return json.loads(p.read_bytes())
class Plan(Pilot):
    conditional_jury=True
    terminal_ballot=True
    def __init__(self,c,bank,owner,active,rivals):
        # 0 physical, 1..12 hidden-world projections, 13 proposed first move.
        forecast=np.tile([0,1,1,1,1,2,2,2,2,3,3,3,3,0],(len(owner),1))
        forecast[~active,:7]=[0,1,1,2,2,3,3]
        forecast[:,0]=rivals
        super().__init__(c,bank,owner.repeat(14),np.ones(len(owner)*14,dtype=bool),forecast.ravel())
        z=torch.load(c.proof,map_location="cpu",weights_only=True)
        meta=z["info"]
        if (meta["driver"]!=sha(Path(__file__).with_name("proof_market.py"))or
            meta["teacher"]!=sha(c.teacher)or meta["clock"]!=sha(c.clock)or
            any(q["bank"]!=bank.rules_hash or q["actor"]!=sha(c.direct) or q["finish"]!=sha(c.finish)
            or q["seed"]==c.seed for q in meta["origins"])):raise ValueError("foreign proposal")
        self.crit,self.clock=context(c.clock,c.teacher);self.proofs=[]
        for st in z["states"]:
            m=Proof(meta["features"],meta["width"]);m.load_state_dict(st)
            self.proofs.append(m.cuda().eval())
        self.floor=max(.0025,float(meta["cut"])*.5)
        self.training=False
        self.treatment=torch.as_tensor(active,device="cuda")
        self.asked=torch.zeros_like(self.treatment)
        self.activate=torch.zeros(len(owner)*14,device="cuda",dtype=torch.bool)
        self.changed=torch.zeros_like(self.activate,dtype=torch.long)
        self.origin=torch.full_like(self.asked,-100,dtype=torch.long)
        self.follows=[]
        self.debt=torch.zeros_like(self.asked)
        self.rows=[]
        self.rolls=0
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(head,slab[:,:n],e,a,"cuda")
        gid,slot,seat=h[:,0].long(),h[:,8].long(),h[:,1].long()
        if (slot<0).any() or (slot>12).any() or (h[:,5]>=0).any():raise ValueError("foreign advice")
        uid=gid*14+slot
        if uid.unique().numel()!=len(uid):raise ValueError("lane collision")
        physical=slot==0
        own=self.uid[uid]==seat;turn=h[:,4].long();lane=uid*2+seat;p=self.p
        self.rolls+=int((~physical).sum())
        due=physical&self.debt[gid]
        if ((h[:,9]<1)|(h[:,9]>4))[due].any():raise ValueError("missing vote")
        accept=uid[due&((h[:,9]==1)|(h[:,9]==4))]
        ok=accept*2+self.uid[accept]
        if len(ok):p.program.inherit(ok,ok+26)
        self.activate[uid[due]]=h[due,9]>=3
        self.debt[gid[due]]=False
        q,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=q.masked_fill(pad,-torch.inf).argmax(1);request=torch.full_like(answer,-1)
        start=physical&own&(turn==0)&(self.opening[uid]<0)
        self.opening[uid[start]]=answer[start]
        for j,model in enumerate(self.models,1):
            r=torch.where(~own&(turn>0)&(h[:,3]>1)&(self.rival[uid]==j))[0]
            if len(r):
                z,_=model.public_actions(ctx[r],y[r],legal_pad_mask=pad[r],with_pairs=False,
                      global_vec=g[r],entity_feats=x[r],entity_pad_mask=ep[r])
                answer[r]=z.masked_fill(pad[r],-torch.inf).argmax(1)
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if len(k):
            key=lane[k];u=uid[k];t=turn[k];mask=pad[k]
            ex=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
            now,_=p.actor.public_actions(ctx[k],y[k],legal_pad_mask=mask,with_pairs=False,
                  global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
            raw,cache=p.program.propose(key,t,g[k],x[k],y[k],ex,mask,ep[k],now.to(q.dtype))
            win,_,_,cert,reach,_=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],mask,raw)
            locked=cert>=.35
            base=torch.where(locked,win,raw.argmax(1))
            ctx0=torch.cat((g[k],ctx[k].float(),cert[:,None],reach[:,None]),1)
            prior=raw.masked_fill(mask,-torch.inf).log_softmax(1).clamp(-80,0)
            pack=(ctx0.half().float(),x[k].half().float(),y[k].half().float(),ep[k],mask,base,prior.half().float())
            _,play,_,_,_=self.advance_pair(pack,u,t,locked)
            answer[k]=play
            primary=physical[k]&(h[k,6]==1)&~self.asked[gid[k]]
            since=t-self.origin[gid[k]]
            revise=self.activate[u]&(since>0)&(since<=2)&(self.changed[u]!=t)
            j=torch.where((primary|revise)&(self.live[u]<0)&~locked)[0]
            if len(j):
                x0=torch.cat((pack[1][j],ex[j,:e].half().float()),2)
                y0=torch.cat((pack[2][j],ex[j,e:].half().float()),2)
                vec=embed(self.crit,self.clock,pack[0][j,:15],x0,y0,ep[k[j]],mask[j],base[j])
                scores=torch.stack([m(vec).sigmoid()for m in self.proofs])
                pr=prior[j].masked_fill(mask[j],-torch.inf)
                pr.scatter_(1,base[j,None],-torch.inf)
                allow=torch.zeros_like(mask[j]).scatter_(1,pr.topk(min(3,a),dim=1).indices,True)
                z=score(scores).masked_fill(~allow|~torch.isfinite(pr),-torch.inf)
                high,pick=z.max(1);ask=torch.where(primary[j]&(high>=self.floor))[0]
                shift=torch.where(revise[j]&(high>=self.floor))[0]
                if len(shift):
                    sx=j[shift];m=pick[shift]
                    self.changed[u[sx]]=t[sx]
                    play[sx]=m;answer[k[sx]]=m
                    self.follows.append(torch.stack((gid[k[sx]],slot[k[sx]],t[sx],self.seen[u[sx]],base[sx],m),1).int().cpu().numpy())
                if len(ask):
                    r=j[ask];orig=key[r];price=pick[ask]
                    request[k[r]]=price
                    self.asked[gid[k[r]]]=True;self.debt[gid[k[r]]]=True
                    # Copy ONLY owner's observed recurrent prior. Opponents
                    # start with empty memory and an independent invented hand.
                    p.program.inherit(orig+26,orig)
                    p.program.apply(orig+26,price,tuple(f[r]for f in cache))
                    self.origin[gid[k[r]]]=t[r]
                    for col in range(1,13):
                        if (col-1)%4>=2:self.activate[u[r]+col]=self.treatment[gid[k[r]]]
                        p.h[orig+2*col]=p.h[orig]
                        p.program.inherit(orig+2*col,orig if col%2 else orig+26)
                        if col%2:p.program.apply(orig+2*col,base[r],tuple(f[r]for f in cache))
                    self.rows.append(torch.stack((gid[k[r]],t[r],self.seen[u[r]],base[r],price),1).int().cpu().numpy())
            p.program.apply(key,play,cache);self.seen[u]+=1
        return torch.stack((answer,request),1).int().cpu().numpy()

def run(c):
    if c.count%544:raise ValueError("full grid")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    active=np.zeros(len(owner),bool);active[play]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    for p in (c.candidate,c.proof):
        if read(p.parent/"summary.json")["sha"]!=sha(p):raise ValueError("unfrozen")
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    player=Plan(c,bank,owner,active,rivals.repeat(2))
    save(root/"protocol.json",dict(version="conditional-jury-135",split="train",assignment=sha(root/"assignment.json"),
        bank=bank.rules_hash,seed=c.seed,actor=sha(c.direct),finish=sha(c.finish),suffix=sha(c.candidate),proof=sha(c.proof),
        rivals=[sha(p)for p in c.rivals],threshold=player.floor,driver=sha(__file__),engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),
        scope="two vs four contingent policies under identical beliefs; physical only after settlement"))
    def report(out,rows,done,n,t):
        save(c.job/"public.json",dict(generation=c.generation,phase="collect",roots=done,requested=n,steps=rows,workers=c.workers))
        print("JURY",done,n,rows,round(t,1),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
        player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,turn_critic=True,critic_train=True)
    h=np.concatenate(player.rows);m=player.opening[::14].cpu().numpy()
    follow=np.concatenate(player.follows) if player.follows else np.empty((0,6),'i4')
    raw={v["id"]:v for v in map(json.loads,(root/"arena/games.jsonl").open())}
    if (len(raw)!=len(owner)or len(set(h[:,0]))!=len(h) or
        (m<0).any()or (m[play]!=m[ctrl]).any()):raise ValueError("protocol")
    cells=set()
    for a,b in zip(play,ctrl):
        aa,bb=raw[a],raw[b]
        if any(aa[k]!=bb[k]for k in ("shuffle","first","i","lseat","deck0","deck1")):raise ValueError("root")
        cells.add((aa["first"],aa["deck0"],aa["deck1"],aa["lseat"]))
    if len(cells)!=544:raise ValueError("incomplete")
    # Compare identical initial bids, common random worlds, and the same
    # first two policy scores in every one. The extra policy is not a
    # different deal and cannot relabel an inconclusive baseline.
    bids={k:(t,s,b,a)for k,t,s,b,a in h}
    checks=[];traces=[];compare=[]
    for i,(a,b)in enumerate(zip(play,ctrl)):
        f,g=raw[a]["ballot"],raw[b]["ballot"]
        if (a in bids)!=f["requested"] or (b in bids)!=g["requested"] or bids.get(a)!=bids.get(b):
            raise ValueError("unequal opening request")
        if not f["requested"]:continue
        l,r=f["reviews"],g["reviews"]
        if len(l)!=1 or len(r)!=1:raise ValueError("ballot not unique")
        l,r=l[0],r[0]
        x,y=l["terminals"],r["terminals"]
        if l["arms"]!=4 or r["arms"]!=2 or len(x)!=12 or len(y)!=6:raise ValueError("arity")
        if x[0::4]!=y[0::2] or x[1::4]!=y[1::2] or l["anchor"]!=r["chosen"]:
            raise ValueError("different hypothetical incumbent")
        if (f["initial"],f["alternative"])!=bids[a][2:]:raise ValueError("offer mismatch")
        po=np.asarray([0 if w==-2 else -9 if w in (-1,None) else 1 if w==seat[i]else -1 for w in x]).reshape(3,4)
        changed=l["chosen"]>=2
        if changed:
            d=po[:,l["chosen"]]-po[:,l["anchor"]]
            if d.min()<0 or d.max()<=0 or (po[:,l["chosen"]]==-9).any():raise ValueError("invalid override")
        checks.append((i,l["turn"],l["anchor"],l["chosen"],l["margin"]))
        traces.append(po)
    checks=np.asarray(checks)
    final=games[np.stack((ctrl,play),1),1]
    if (final==-1).any():raise ValueError("incomplete")
    v=np.where(final==-2,.5,(final==seat[:,None]).astype("f"))
    d=v[:,1]-v[:,0]
    accept=np.zeros(c.count,bool);accept[checks[:,0]]=checks[:,3]>=2
    flips=np.zeros(c.count,bool);flips[checks[:,0]]=checks[:,2]!=(checks[:,3]%2)
    real=follow[follow[:,1]==0]
    revised=np.zeros(c.count,bool);revised[real[:,0]//2]=True
    if not active[real[:,0]].all()or np.any(revised&~accept)or np.any(d[~(flips|revised)]!=0):
        raise ValueError("nonidentical physical outcome without a deviation")
    def group(idx):
        return dict(pairs=int(idx.sum()),active_wins=int((v[idx,1]==1).sum()),control_wins=int((v[idx,0]==1).sum()),
            active_draws=int((v[idx,1]==.5).sum()),control_draws=int((v[idx,0]==.5).sum()),net=float(d[idx].sum()),
            gains=int((d[idx]>0).sum()),losses=int((d[idx]<0).sum()))
    p=root/"probe.npz";np.savez_compressed(p,h=h,reply=follow,policy=checks,world=np.asarray(traces),payoffs=v)
    result=dict(all_effect=group(ids>=0),active_effect=group(accept),rivals=[group(rivals==i)for i in range(4)],
        changed_first=group(flips),continued=group(revised),both=group(flips&revised),later_only=group(revised&~flips),
        unknown=0,unchanged_mismatch=0,mulligan_difference=0,complete=c.count,games=2*c.count,trial=False,
        requests=len(checks),yes=int(accept.sum()),branches=player.rolls,reactions=len(real),gain_ci95=ci(d.tolist()),
        receipt=sha(root/"arena/games.jsonl"),timing=t,tape=sha(p))
    save(root/"summary.json",result);print("PLANS",result["all_effect"],result["active_effect"],result["both"],flush=True)
    save(c.job/"public.json",dict(generation=c.generation,phase="done",roots=c.count*2,requested=c.count*2,steps=t["rows"],workers=c.workers))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","clock","teacher","proof"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    c=p.parse_args();c.mode="collect";c.public_futures=True
    run(c)
