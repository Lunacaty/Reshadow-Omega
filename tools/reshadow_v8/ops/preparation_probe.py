"""R78. Learn WHEN a preparation is worth its cost.
A random prefix is sampled before play. Both arms run exactly the same
recurrent controller from the opening through terminal. The challenger
alone asks a neural proposal to replace a single choice at that prefix;
the replacement, not the discarded proposal, becomes the student's past.
No replay, sampled world, handcrafted goal or special-card test.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from neural_duel import Match,run
from delay_rank import model,score,net_gain
from wave import sha
VERSION="neural-preparation-probe-78"

def read(p):return json.loads(p.read_bytes())

def propose(net,student,pack,prior,history):
    ctx,x,y,ep,pad,base,lp=pack
    n=len(base)
    state,menu,origin=student.encode(*pack)
    gate,choice,_=student.evaluate(state,menu,origin,history,pad)
    action,p,role=student.select(gate,choice,base)
    direct=torch.where(p>=prior,action,base)
    return (state,menu,origin),direct,p,gate,choice

def proposals(net,pack,choice,lottery):
    ctx,x,y,ep,pad,base,lp=pack
    ban=pad.scatter(1,base[:,None],True)
    scores=net(ctx[:,:16],x,y,ep,pad,base)
    a=score(scores,y,base).masked_fill(ban,-torch.inf).argmax(1)
    b=choice[:,:,0].masked_fill(ban,-torch.inf).argmax(1)
    c=lp.masked_fill(ban,-torch.inf).argmax(1)
    pos=((~pad).sum(1)-1)*lottery
    j=pos.long();j=j+(j>=base).long()
    return torch.stack((a,b,c,j),1),net_gain(scores)

def observe(pack,encoded,hidden,gate,choice,candidates,value,t,f):
    ctx,x,y,ep,pad,base,lp=pack
    state,menu,origin=encoded
    row=torch.arange(len(base),device=base.device)
    column=candidates
    options=menu[row[:,None],column]
    prefs=choice.softmax(1)
    # No teacher action, winning score, name, deck label, fingerprint or
    # raw entity number in the feature space. A lottery never enters it.
    change=value[row[:,None],column]
    base_rank=lp[row,base].clamp_min(-12)/12.
    summary=torch.stack((base_rank,ctx[:,208],ctx[:,209],t.float()/20.,
          f.float()/50.,(~pad).sum(1).float()/40.),1)
    matrix=(column[:,:,None]==column[:,None,:]).float()
    features=torch.cat((state,hidden,origin,gate.softmax(1),summary),1)
    extras=torch.cat((options,change,prefs[row[:,None],column],matrix,
                      lp[row[:,None],column,None].clamp_min(-12)/12.),2)
    return features,extras

class Probe(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        self.offer=model(c.proposer)
        rand=np.random.default_rng(c.seed+5627)
        count=len(owner)//2
        def tensor(v):return torch.as_tensor(v,device="cuda").repeat_interleave(2)
        self.when=tensor(rand.permutation(count)%24)
        self.who=tensor(rand.permutation(count)%4)
        self.u=tensor(rand.random(count))
        self.rows=[]
    def advance_pair(self,pack,uid,t,locked):
        history=self.past[uid]
        encoded,current,conf,gate,choice=propose(self.offer,self.student,pack,self.cut,history)
        state,menu,origin=encoded
        next_move=current.clone()
        # In particular, we never pre-empt a closing move to manufacture
        # a disagreement, and never skip an unfavourable terminal score.
        take=(self.arm[uid]>0)&(self.edits[uid]==0)&(self.seen[uid]>=self.when[uid])&~locked&(current==pack[5])
        z=torch.where(take)[0]
        if len(z):
            ids=uid[z];turn=t[z];at=self.seen[ids]
            features=tuple(v[z] for v in pack)
            candidates,value=proposals(self.offer,features,choice[z],self.u[ids])
            par=tuple(v[z] for v in encoded)
            contexts,ratings=observe(features,par,history[z],gate[z],choice[z],candidates,value,turn,at)
            mode=self.who[ids]
            target=candidates.gather(1,mode[:,None]).squeeze(1)
            if (target==current[z]).any() or features[4].gather(1,target[:,None]).any():
                raise ValueError("invalid alternative")
            next_move[z]=target
            head=torch.stack((ids,turn,at,self.when[ids],mode,current[z],target),1)
            self.rows.append((head.int().cpu().numpy(),candidates.int().cpu().numpy(),
                    contexts.half().cpu().numpy(),ratings.half().cpu().numpy()))
        event=self.student.trace(state,menu,origin,next_move)
        _,now=self.student.memory(event[:,None],history[None].contiguous())
        return current,next_move,now[0],torch.ones_like(uid),conf
    def training_data(self,root,games,ctrl,play,seat):
        h,menu,ctx,features=[np.concatenate(v) for v in zip(*self.rows)]
        q=h[:,0]//2
        if (not np.array_equal(play[q],h[:,0]) or len(np.unique(q))!=len(q) or
             np.any(self.edits.cpu().numpy()>1) or self.edits.sum().item()!=len(q)
             or not np.array_equal(menu[np.arange(len(q)),h[:,4]],h[:,6])
             or not np.isfinite(ctx).all() or not np.isfinite(features).all()):
            raise ValueError("off-policy probe")
        end=games[np.stack((play[q],ctrl[q]),1),1]
        scores=np.where(end==-2,.5,(end==seat[q,None]).astype("f"))
        change=scores[:,0]-scores[:,1]
        store=root/"prepared.npz"
        np.savez_compressed(store,h=h,candidates=menu,context=ctx,features=features,score=scores.astype('f'))
        def counts(k):
            z=change[k]
            return dict(n=len(z),gain=int((z>0).sum()),loss=int((z<0).sum()),net=float(z.sum()))
        result=dict(sha=sha(store),columns=[int(ctx.shape[1]),int(features.shape[2])],
            tested=counts(np.ones(len(q),bool)),early=counts(h[:,1]<=4),
            modes=[counts(h[:,4]==j) for j in range(4)])
        print("PROBE",result,flush=True)
        return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","proposer"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args()
    data=read(c.proposer.parent/"summary.json")
    if not data["trial"] or data["sha"]!=sha(c.proposer) or c.budget!=0:
        raise ValueError("wrong prospect")
    c.scope="identical direct students, exactly one exploratory proposal on an eligible prefix"
    c.explore=True;c.variant=VERSION
    c.manifest=dict(proposer=sha(c.proposer),probe=sha(__file__),lottery="balanced 24 prefixes and four generators")
    run(c,Probe)
