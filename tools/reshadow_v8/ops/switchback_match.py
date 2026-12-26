"""R87: a verified activation followed by a visible, revisable trigger.
One discovery projection can suggest a pair; all four new projections
simultaneously test neither change, A, B, and both. No control can read
a challenger or its initial estimate. No outcomes enter the live policy.
"""
import argparse,json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import torch
from wave import inputs,sha
from intent_match import Match,run
from tournament_match import Selector,encode_state,encode_act,read

class Switch(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        self.paired_switchback=True;self.collect_trials=False
        self.ranker=Selector(SimpleNamespace(candidate=c.market,encoder=c.encoder,
                              direct=c.direct,finish=c.finish),bank)
        self.advanced=np.zeros(len(owner),bool);self.tried=np.zeros(len(owner),int)
        self.last=np.full(len(owner),-1)
    def prioritize(self,h,slab,e,a,k,uid,pad,base,alternative):
        rows=k.cpu().numpy();ids=h[rows,0]
        eligible=self.active[ids]&(h[rows,5]<0)&~self.advanced[ids]&(self.tried[ids]<2)&(self.last[ids]!=h[rows,4])
        requested=self.advanced[ids].copy()
        selected=alternative.clone()
        if not eligible.any():return selected,requested
        j=np.flatnonzero(eligible);p=k.cpu()[j]
        n=16+52*e+172*a
        g,x,y,ep,_,_=inputs(h[rows[j]],slab[p,:n],e,a,base.device)
        extra=slab[p,n:n+24*(e+a)].reshape(-1,e+a,24).to(base.device)
        context=encode_state(g.half().float(),torch.cat((x,extra[:,:e]),2).half().float(),ep)
        ops=encode_act(torch.cat((y,extra[:,e:]),2).half().float())
        option,price,prior,vote=self.ranker.choose(context,ops,pad[j],base[j])
        # No approval from a network. Its sign can only request work. The
        # independently sampled four-way test decides the eventual action.
        ok=((price>0)&(y[:,0,0]>=0)).cpu().numpy()
        selected[j]=torch.where(price>0,option,selected[j])
        requested[j[ok]]=True
        self.fresh=ids[j[ok]]
        self.tried[self.fresh]+=1;self.last[self.fresh]=h[rows[j[ok]],4]
        return selected,requested
    def considered(self,h,rows,request,response):
        if (response[:,1]!=0).any():raise ValueError("unintended menu treatment")
        changed=response[rows,0]>=0
        ids=h[rows[changed],0]
        if not self.active[ids].all():raise ValueError("unexpected branch")
        self.advanced[ids]=True
    def certify(self,root,raw,log,play,ctrl,valid,stats,train):
        if any(raw[i].get("switchback") for i in ctrl) or not read(root/"arena/design.json")["paired_switchback"]:
            raise ValueError("control exposure")
        records=[raw[i]["switchback"] for i in play]
        counts=np.bincount(log[:,0],minlength=len(self.active))
        if len(log)!=counts[play].sum():raise ValueError("control changed")
        for i,x in zip(play,records):
            if (x["proposals"]*4!=x["worlds"] or x["issued"]>1 or x["fired"]!=x["same"]+x["changed"]
                or x["fired"]>x["issued"] or x["questions"]>2 or x["joint"]<x["issued"] or
                x["issued"]+x["changed"]!=counts[i] or x["changed"]<x["beyond"]
                or x["scheduled_two"]>x["issued"]):raise ValueError("four-way accounting")
            table=raw[i].get("switch_pairs")
            if not train:
                if table is not None:raise ValueError("training data in held mode")
                continue
            if table is None and x["proposals"]==0:table=[]
            if len(table)!=x["proposals"] or sum(t[5] for t in table)!=x["issued"]:
                raise ValueError("missing cross-effect")
            for row in table:
                m=np.asarray(row[6:]).reshape(4,4)
                d=m[:,3,None]-m[:,:3]
                approve=bool(m.min()>=0 and d.min()>=0 and (d.min(1)>0).any() and d.sum(0).min()>=2)
                if approve!=bool(row[5]):raise ValueError("invalid signature")
        report={k:int(sum(q[k] for q in records)) for k in records[0]}
        out=dict(switchback=report,requested=int(self.tried.sum()))
        for k in ("questions","missed","repaired","proposals","issued","fired","changed","same","early","beyond"):
            out["switch_"+k]=stats(valid&np.array([q[k]>0 for q in records]))
        out["issued_cost"]=sum(raw[i]["intervention"]["rollouts"] for i in play)
        out["issued_nodes"]=sum(raw[i]["intervention"]["nodes"] for i in play)
        return out

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","learner","transit"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--response",choices=("relay",),default="relay")
    p.add_argument("--time-policy",type=Path)
    p.add_argument("--adaptive-terminal",action="store_true")
    p.add_argument("--outcome-options",action="store_true")
    p.add_argument("--paired-menu",action="store_true")
    p.add_argument("--revisable-exchange",action="store_true")
    p.add_argument("--future-exchange",action="store_true")
    p.add_argument("--contested-window",action="store_true")
    p.add_argument("--marginal",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--qualifier",type=Path)
    p.add_argument("--market",type=Path,required=True)
    p.add_argument("--encoder",type=Path,required=True)
    c=p.parse_args()
    if (not c.revisable_exchange or not c.marginal or c.future_exchange or c.contested_window or
        c.budget!=12):raise ValueError("wrong assignment")
    c.study_id="public-switchback-87"
    c.study_scope="E389 matched; one visibility-conditioned joint intervention; four independent factorial worlds."
    c.policy_data=dict(switch_policy=sha(__file__),market=sha(c.market),encoder=sha(c.encoder),
        offers=sha(Path(__file__).with_name("tournament_match.py")),candidate_interface=sha(Path(__file__).with_name("effect_tournament.py")))
    if c.mode=="direct":
        ref=read(c.qualifier/"protocol.json");stats=read(c.qualifier/"summary.json")
        if (not stats["trial"] or ref["seed"]==c.seed or ref["version"]!=c.study_id or ref["split"]!="train"
            or any(ref[k]!=v for k,v in c.policy_data.items()) or ref["engine"]!=sha("bin/DeckSearch.dll")
            or ref["driver"]!=sha(Path(__file__).with_name("intent_match.py"))
            or ref["rivals"]!=[sha(p) for p in c.rivals]):raise ValueError("invalid prequalification")
    run(c,Switch)
