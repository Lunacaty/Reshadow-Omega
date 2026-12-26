"""Terminally supervised price of a public, fully executed planning branch.

Keep the existing estimator as a prior. Learn residuals from environments
fixed before voting, with a second, prior-free head for actual own turns.
All forecasts are computed from the current public information set. No arm,
world, assignment, opponent model, hidden order or outcome is an input.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from wave import save,sha,V8RuleBank,ROSTER
from program_student import CAPSULE
from finish_sequence import block

MODEL="settlement-rank-1"
N=4

class Afterstate(nn.Module):
    def __init__(self,w):
        super().__init__()
        self.actor=nn.LayerNorm(192)
        self.globals=block(192+15,w)
        self.objects=block(75,w)
        self.interact=block(w*3,w)
        self.reduce=block(w*5+4,w)
        self.payout=nn.Linear(w,1)
        self.correction=nn.Sequential(block(w+4,w//2),nn.SiLU(),nn.Dropout(.085),nn.Linear(w//2,1))
        nn.init.zeros_(self.correction[-1].weight);nn.init.zeros_(self.correction[-1].bias)
    def forward(self,g,x,h,exists,prior):
        context=self.globals(torch.cat((self.actor(h),g),1))
        pieces=self.objects(x)
        focus=context[:,None,:].expand_as(pieces)
        values=self.interact(torch.cat((pieces,focus,focus*pieces),2))
        me=x[:,:,0]>0
        hand=me&(x[:,:,1]>0)
        board=x[:,:,2]>0
        layer=torch.stack((hand,board&me,board&~me,~(hand|board)),1)
        sets=(layer&exists[:,None,:]).float()
        n=sets.sum(2)
        pool=torch.bmm(sets,values)/n.clamp(min=1).sqrt().unsqueeze(2)
        z=self.reduce(torch.cat((context,pool.flatten(1),torch.log1p(n)),1))
        raw=self.payout(z).squeeze(1)
        l=torch.logit(prior.clamp(.002,.998))
        f=torch.stack((l/3,prior,raw.detach().sigmoid(),raw.detach().sigmoid()-prior),1)
        bump=self.correction(torch.cat((z,f),1)).squeeze(1)
        # Local bounded change to a frozen price, never an override of
        # a resolved win or loss. Only nonterminal predictions enter.
        return raw,l+1.8*torch.tanh(bump/1.8)


def valuation(p,bank):
    state=torch.load(p,map_location="cuda",weights_only=True)
    if (state["version"]!=MODEL or state["code"]!=sha(__file__) or state["bank"]!=bank.rules_hash or
        state["roster"]!=ROSTER or state["parent"]!=CAPSULE or state["driver"]!=sha(Path(__file__).with_name("shadow_price.py"))):
        raise ValueError("outside fitted boundary")
    voters=[]
    for saved in state["members"]:
        model=Afterstate(state["width"]).cuda().eval()
        model.load_state_dict(saved)
        voters.append(model)
    if len(voters)!=N:raise ValueError("missing ensemble")
    def quote(g,x,h,valid,prior):
        batch=(g.cuda().float(),x.cuda().float(),h.float(),torch.as_tensor(valid,device="cuda"),
                torch.as_tensor(prior,device="cuda",dtype=torch.float32))
        return torch.stack([q(*batch)[1].sigmoid() for q in voters],0).mean(0).cpu().numpy()
    return quote

def decision(rates):
    # Mirror the six-policy vote. Compare all alternatives in the same
    # three worlds, retaining a simpler plan unless the extra change
    # also pays relative to that simpler plan.
    def compare(a,b):
        dx=rates[:,:,a]-rates[:,:,b]
        avg=dx.mean(1);err=dx.std(1,ddof=1)/np.sqrt(3)
        good=(avg>err+.006)&((dx>0).sum(1)>=2)
        return good,avg-err
    best=np.zeros(len(rates),int);adv=np.zeros(len(rates))
    for a in range(1,6):
        good,u=compare(a,0)
        if a in (3,5):
            for b in (1,a-1):
                good&=~compare(b,0)[0]|compare(a,b)[0]
        k=good&(u>adv)
        best[k]=a;adv[k]=u[k]
    return best

def effect(diff,deal):
    agg=np.bincount(deal,weights=diff)
    return dict(net=float(diff.sum()),up=int((diff>0).sum()),down=int((diff<0).sum()),
           cluster_scale=float(np.sqrt(agg@agg)),changes=int(np.count_nonzero(diff)))

def score(w,groups,lookup,observed,final,rates,estimate):
    # Each hypothetical group belongs to the same unseen physical
    # opening as every sibling. No repeated worlds counted as games.
    mask=lookup>=0
    new=rates.copy()
    new[mask]=np.round(estimate[lookup[mask]],6)
    eligible=(final>=-1).all(1)&(rates>=0).all((1,2))
    original=decision(rates);proposed=decision(new)
    if not np.array_equal(original[eligible],groups[eligible,3]):
        raise ValueError("price reconstruction")
    r=np.arange(len(groups))
    a=rates[r,groups[:,2]];b=new[r,groups[:,2]]
    paid=(observed>=0)&(final>=-1)
    def test(v):
        true=(final+1)/2
        gap=true[:,:,None]-true[:,None,:]
        diff=v[:,:,None]-v[:,None,:]
        q=np.triu(paid[:,:,None]&paid[:,None,:]&(gap!=0),1)
        hits=(q&(diff*gap>0)).sum();miss=(q&(diff*gap<0)).sum()
        brier=float(((true[paid]-v[paid])**2).mean())
        return dict(correct=int(hits),wrong=int(miss),tie=int(q.sum()-hits-miss),brier=brier)
    before=test(a);after=test(b)
    d=(final[r,proposed]-final[r,original])/2.
    changed=eligible&(proposed!=original)
    v=effect(d[eligible],groups[eligible,0]//2)
    bench=effect((final[r,original]-final[:,0])[eligible]/2.,groups[eligible,0]//2)
    direct=effect((final[r,b.argmax(1)]-final[r,a.argmax(1)])[eligible]/2.,groups[eligible,0]//2)
    # Opening-blocked cross-fitting is used only to screen; it can
    # never serve as the deployed controller's blind result.
    ok=(after["brier"]<before["brier"] and v["net"]>v["cluster_scale"] and
        after["correct"]-after["wrong"]>=before["correct"]-before["wrong"])
    return dict(parameters=w,before=before,after=after,switched=int(changed.sum()),
           previous_vs_none=bench,shadow_vote=v,one_world=direct,external_trial=bool(ok))

def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    bank=V8RuleBank.from_json(c.bank)
    source=c.input
    p=json.loads((source/"protocol.json").read_text())
    d=json.loads((source/"arena/design.json").read_text())
    receipt=json.loads((source/"summary.json").read_text())
    if (p["split"]!="train" or p["bank"]!=bank.rules_hash or p["policy"]!=CAPSULE or
        p["version"]!="dueling-settlement-1" or p["solver"] or p["driver"]!=sha(Path(__file__).with_name("shadow_price.py")) or
        not d.get("training_critic") or not d.get("turn_credit") or not d.get("turn_evidence") or
        d["seed"]!=p["seed"] or receipt["unknown"] or receipt["incomplete"]):
        raise ValueError("ineligible cohort")
    c.out.mkdir()
    proof=receipt["boundaries"]
    if sha(source/"boundary.npz")!=proof["boundary"] or sha(source/"after_play.npz")!=proof["labels"]:
        raise ValueError("mismatched boundary")
    with np.load(source/"boundary.npz") as obs, np.load(source/"after_play.npz") as truth:
        h,g,x,m=[obs[k] for k in ("h","g","x","m")]
        groups,final,lookup,selected,obs_y,rates=[truth[k] for k in ("cohort","truth","lookup","selected","observation","price")]
    if np.max(h[:,0])>=2*p["count"] or m.shape!=(len(h),192):raise ValueError("bad identity")
    old=np.where(h[:,1]==0,.5,(-2-h[:,5])/1.e6).astype(np.float32)
    rng=np.random.default_rng(c.seed+2671441)
    level=rng.permutation(p["count"])%N
    split=level[h[:,0]//2]
    legal=(obs_y>=-1)
    base=(h[:,1]==0)&legal
    extra=~base&legal
    n=h[:,4]
    prop=np.arange(n.max())[None,:]
    mask=prop<n[:,None]
    full=np.zeros((len(h),n.max(),x.shape[-1]),dtype=np.float16)
    full[mask]=x
    def tensor(t):return torch.as_tensor(t,device="cuda")
    features=[tensor(z) for z in (g,full,m,mask,old)]
    label=tensor(((obs_y+1)*.5).astype("f"))
    # Only compare *quoted* continuations, never a true terminal
    # against a forecast. Group the six by their exact origin.
    a,b=np.triu_indices(6,1)
    pair=np.stack((selected[:,a],selected[:,b]),-1).reshape(-1,2)
    pair=pair[(pair>=0).all(1)]
    pair=pair[legal[pair].all(1)]
    if not (split[pair[:,0]]==split[pair[:,1]]).all():raise ValueError("wrong shadow origin")
    matched=obs_y[pair[:,0]]!=obs_y[pair[:,1]]
    if matched.sum()<N*5:raise ValueError("too few distinct counterfactuals")
    forecast=np.full(len(h),np.nan)
    models=[];opt_states=[]
    def get(ix):
        return [z[ix].float() if z.dtype!=torch.bool else z[ix] for z in features]
    pcount=0
    for fold in range(N):
        fit=split!=fold
        holdout=np.flatnonzero(~fit&~base)
        actual=tensor(np.flatnonzero(base&fit));virtual=tensor(np.flatnonzero(extra&fit))
        changed=tensor(pair[fit[pair[:,0]]&matched]);same=tensor(pair[fit[pair[:,0]]&~matched])
        net=Afterstate(c.width).cuda()
        model_size=sum(v.numel() for v in net.parameters())
        opt=torch.optim.AdamW(net.parameters(),lr=.0006,weight_decay=.035)
        def sample(pool,n):
            return pool[torch.randint(len(pool),(n,),device="cuda")]
        for step in range(c.steps):
            # Pair members stay adjacent. Different outcomes are sampled
            # separately. Absolute calibration uses unconditioned samples.
            pairs=torch.cat((sample(changed,28),sample(same,20)),0)
            ids=torch.cat((sample(actual,64),sample(virtual,64),pairs.flatten()))
            target=label[ids]
            dense,offer=net(*get(ids))
            loss=F.binary_cross_entropy_with_logits(dense[:128],target[:128])
            loss=loss+F.binary_cross_entropy_with_logits(offer[64:128],target[64:128])
            direction=target[128:].view(-1,2);z=offer[128:].view(-1,2)
            change=z[:,0]-z[:,1];delta=direction[:,0]-direction[:,1]
            margin=F.softplus(-delta[:28]*change[:28]).mean()
            loss=loss+.16*margin+.017*change[28:].square().mean()
            opt.zero_grad(set_to_none=True);loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.5);opt.step()
            pcount+=1
            if step%100==0 or step+1==c.steps:
                print("REPRICE",fold,step+1,c.steps,round(float(loss),5),flush=True)
                save(c.job/"public.json",dict(generation=1,phase="train",steps=pcount,roots=pcount,requested=N*c.steps))
        with torch.inference_mode():
            net.eval()
            for start in range(0,len(holdout),512):
                part=holdout[start:start+512]
                forecast[part]=net(*get(tensor(part)))[1].sigmoid().cpu().numpy()
        models.append(net.state_dict());opt_states.append(opt.state_dict())
    if not np.isfinite(forecast[~base]).all():raise ValueError("missing cross prediction")
    evaluation=score(model_size,groups,lookup,selected,final,rates,forecast)
    stats=dict(version=MODEL,code=sha(__file__),driver=p["driver"],bank=bank.rules_hash,parent=CAPSULE,
               roster=ROSTER,width=c.width,source=sha(source/"summary.json"),steps=c.steps,seed=c.seed)
    dst=c.out/"price.pt"
    torch.save(dict(**stats,members=models),dst)
    torch.save(dict(**stats,members=models,optimizers=opt_states),c.out/"restart.pt")
    np.savez_compressed(c.out/"forecast.npz",fold=split,price=forecast)
    save(c.out/"summary.json",dict(**stats,sha=sha(dst),restart=sha(c.out/"restart.pt"),
          calibration=evaluation,physical=int(base.sum()),realized=int(extra.sum()),
          same=int((~matched).sum()),opposite=int(matched.sum()),updates=pcount))
    print("CROSS-FIT",evaluation,flush=True)
if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for key in ("input","out","job","bank"):cli.add_argument("--"+key,required=True,type=Path)
    for key in ("steps","width","seed"):cli.add_argument("--"+key,required=True,type=int)
    train(cli.parse_args())
