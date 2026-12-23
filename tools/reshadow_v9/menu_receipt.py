"""Observational evidence after a bound proposal, never a selector or a label.

We compare with a recovered *printed* option, not assumed semantic identity.
The observing seat's own hand identities are used only to follow a physical
card. No opponent-private row or unseen deck order ever enters this table.
"""
import gzip,json
from collections import defaultdict,Counter
import numpy as np

FIELDS=("hp","foe_hp","pp","max_pp","hand","foe_hand","board","foe_board","can_deploy",
    "can_attack","face_power","at_risk","opening_stock","priced_substitute","ready_again",
    "deployed_original","converted_original","legal_count","overlap")
PRIMARY=(2,1,12)
OTHER=(15,14,13)


def hand(x,rules):
    ids=np.flatnonzero((x[:,0]>.5)&(x[:,7]>.5))
    found={int(i):((int(round(x[i,15]*32)),int(round(x[i,12]*4))),int(rules[i]),int(round(x[i,13]*10)))for i in ids}
    if len(set(key for key,_,_ in found.values()))!=len(ids):raise ValueError("duplicate hand ref")
    return found


class Consequences:
    def __init__(self):
        self.origins={}
        self.branch=defaultdict(dict)

    def observe(self,m,g,x,er,leg,sub,ptr,idx,picks,proposal,runner):
        w=leg.shape[1]
        for i in np.flatnonzero(m[:,4]==m[:,13]):
            p,a,t,e,n=map(int,m[i,[2,3,5,6,8]])
            if not a and proposal[i]<0:continue
            if not a and (p in self.origins or m[i,9]!=1 or runner[i]<0):raise ValueError("double quote")
            if a and p not in self.origins:raise ValueError("future without commitment")
            start=self.origins[p][0]if a else t
            if not start<=t:raise ValueError("clock reversed")
            if t>start+2:continue
            data=self.branch[p].setdefault(a,dict(actions=0,play=0,convert=0,restored=0))
            ent=x[i,:e];actions=leg[i,:n]
            prompt=actions[0,9]>.5
            if a and prompt:continue
            card=hand(ent,er[i,:e])
            k=actions[:,:9].argmax(1)
            if not a:
                # Mark the union spent on any of the competing first actions.
                # The difference is two-sided. A recommendation can *spend*,
                # not just protect. No hard-coded printed identity.
                bits={}
                for j,b in enumerate((int(picks[i]),int(proposal[i]),int(runner[i]))):
                    if k[b]==0:used=[int(sub[i,b])]
                    elif k[b]==2:used=list(map(int,idx[ptr[i*w+b]:ptr[i*w+b+1]]))
                    else:used=[]
                    for key in used:
                        if key in card:bits[key]=bits.get(key,0)|(1<<j)
                plan={card[z][0]:(card[z][1],card[z][2],bit)for z,bit in bits.items()if bit!=7}
                self.origins[p]=(start,plan)
                data['n']=len(plan)
                data['source']=[v[-1] for v in plan.values()]
            plan=self.origins[p][1]
            playable=set(int(b)for b in sub[i,:n][k==0])
            live={v[0]:j for j,v in card.items()}
            key="root" if not a else "now" if t==start else "next" if t==start+1 else "second"
            if key not in data:
                same=len(set(live)&set(plan))
                ready=sum(int(live.get(q)in playable)for q in plan)
                # Distinct substitutes counted once each, not once per
                # missing instance; a single copy cannot replace two.
                replace=0;spare={j for j,v in card.items()if v[0]not in plan}
                for q,(face,cost,_)in sorted(plan.items(),key=lambda z:z[1][1]):
                    if q in live or face<0:continue
                    alt=[j for j in spare if card[j][1]==face and card[j][2]<=cost]
                    if alt:
                        replace+=1;spare.remove(max(alt,key=lambda j:card[j][2]))
                me=(ent[:,7]>.5)&(ent[:,1]>.5)
                foe=(ent[:,7]<-.5)&(ent[:,1]>.5)
                sx=g[i]
                vals=[round(sx[q]*scale) for q,scale in ((1,20),(2,20),(3,10),(4,10),(11,9),(12,9),(13,5),(14,5))]
                vals.extend((len(playable),int((me&(ent[:,20]>.5)).sum()),
                             round(10*ent[me&(ent[:,46]>.5),16].sum()),
                             round(10*ent[foe&(ent[:,89]>.5),16].sum()),same,replace,ready,
                             data['play'],data['convert'],n,len(plan)))
                if len(vals)!=len(FIELDS):raise ValueError("wrong observation width")
                data[key]=list(map(int,vals))
                if key in ('next','second'):data['restored']+=int(replace>0)
            if a:
                move=int(picks[i]);data['actions']+=1
                if k[move]==0:
                    h=card.get(int(sub[i,move]))
                    if h and h[0]in plan:data["play"]+=1
                if k[move]==2:
                    for j in idx[ptr[i*w+move]:ptr[i*w+move+1]]:
                        h=card.get(int(j))
                        if h and h[0]in plan:data["convert"]+=1

    def finish(self,path,cost,events):
        if set(self.origins)!=set(events):raise ValueError("missing committed menu")
        n=cost["complete_prefix"]
        if len(cost["menu_support"])!=n or sum(k>0 for k in cost["menu_support"])!=cost["market_count"]:
            raise ValueError("pricing coverage")
        lock={}
        for p in range(n):
            row=events.get(p);arms=cost["menu_support"][p]
            if row is None:
                if arms:raise ValueError("unexplained prices")
            elif arms not in (-1,-2,2 if row["alias"]else 3):
                raise ValueError("bad forecast arms")
            marks=cost["neural_kinds"][p];values=cost["neural_values"][p]
            if len(marks)!=6 or len(values)!=6:raise ValueError("wrong future count")
            for j,(kind,z)in enumerate(zip(marks,values)):
                if j%3>=arms:
                    if kind or z is not None:raise ValueError("unexpected forecast")
                elif (kind==1 and z in (0,.5,1))or(kind==-1 and z is None):pass
                else:raise ValueError("unsealed forecast")
            if row:
                lock[p]=elect(arms,values)
        payload=dict(fields=FIELDS,stages="first own main decision in each relative turn; no row for early terminal",
                  root="only visible hand versions whose first consumption changes across options; source bits base 1 / proposal 2 / second 4",
                  vote=lock,witness=self.branch)
        with (path/"menu_witness.jsonl.gz").open("xb")as f:
            with gzip.GzipFile(fileobj=f,mode="wb",mtime=0)as z:
                z.write((json.dumps(payload,separators=(',',':'),allow_nan=False)+'\n').encode())
        cost["sealed_choice"]=lock


def elect(arms,values):
    """Only paired forecasts. The real draw and its twin are not arguments."""
    if arms<2:return -1
    if arms not in (2,3)or len(values)!=6:raise ValueError("wrong vote shape")
    if any(values[i]not in (0.,.5,1.)for i in range(6)if i%3<arms):return -1
    # Choose the strongest Pareto improvement only; a tie with the incumbent
    # leaves it untouched. Two alternatives tied with one another defer.
    candidates=[]
    for j in range(1,arms):
        a,b=values[j]-values[0],values[j+3]-values[3]
        if min(a,b)>=0 and a+b>0:candidates.append((a+b,min(a,b),j))
    if not candidates:return 0
    candidates.sort(reverse=True)
    if len(candidates)>1 and candidates[0][:2]==candidates[1][:2]:return 0
    return candidates[0][2]
