"""Counterfactual term loan under an online pre-action veto.

The learned policy offers a specific hold and action. In each of three
independent public worlds, the same frozen anchor and its rival continue
from that decision, with the requested object's duration applied only in
the latter branch. The real game remains at the previous observation.
No physical foe memory or result vector is ever an input to these voters.
"""
import json
import numpy as np
import torch
from term_loans import Loans,describe
from wave import inputs,direct,sha,save


class LoanBallot(Loans):
    def __init__(self,c,bank,seat,lag,policy):
        super().__init__(c,bank,seat,lag,policy)
        self.mem=torch.zeros(len(seat)*14,self.net.cfg.d_model,device="cuda")
        self.slots=torch.arange(1,7,device="cuda")
        self.nominations=0

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        k=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:k],e,a,"cuda")
        gid=q[:,0].long();seat=q[:,1].long();t=q[:,4].long()
        slot=q[:,8].long();real=slot==0;resolved=q[:,9]
        ix=2*(gid*7+slot)+seat
        logits,m,ctx=direct(self.net,g,x,y,ep,pad,self.mem[ix]);self.mem[ix]=m
        logits=logits.masked_fill(pad,-torch.inf);base=logits.argmax(1)
        own=self.seat[gid]==seat
        rows=torch.arange(len(g),device=g.device)
        links=slab[:,-2*a:].view(len(g),a,2).long().to("cuda")
        masks=links[:,:,0];bit=masks[rows,base]
        playable=(y[rows,base,0]>0)&(bit>0)&((bit&(bit-1))==0)
        avoid=((masks&bit[:,None])==0)&~pad
        alt=logits.masked_fill(~avoid,-torch.inf).argmax(1)
        old=self.pin[gid]
        proposal=real&own&(q[:,6]==1)&(old<0)&playable&avoid.any(1)&(t>=self.lag[gid])
        request=torch.full_like(gid,-1)
        sel=torch.nonzero(proposal,as_tuple=True)[0]
        if len(sel):
            menus=slab[:,k:-2*a].view(len(g),e+a,24).to("cuda")
            xx=torch.cat((x[sel],menus[sel,:e]),2)
            yy=torch.cat((y[sel],menus[sel,e:]),2)
            state=describe(g[sel],xx,yy,ep[sel],pad[sel],ctx[sel],base[sel],alt[sel],logits[sel])
            term=self.decide(state)
            offer=sel[term>0]
            request[offer]=alt[offer]
            self.pin[gid[offer]]=t[offer];self.duration[gid[offer]]=term[term>0]
            self.nominations+=len(offer)
            # Synthetic opponents begin with a clean memory. The owner may
            # carry its own already-processed information into each replica.
            children=gid[offer,None]*7+self.slots[None]
            self.mem[2*children+seat[offer,None]]=m[offer,None]
            self.mem[2*children+1-seat[offer,None]]=0
            self.pivots.append((torch.stack((gid[sel],t[sel],base[sel],alt[sel],term),1).int().cpu().numpy(),
                                state.half().cpu().numpy()))
        honoring=((real&(resolved==1))|(~real&(slot%2==0)))
        active=own&honoring&(old>=0)&(t<old+self.duration[gid])
        live=links[:,:,1]>0;allowed=(~live)&~pad
        retry=active&live[rows,base]&allowed.any(1)
        pick=torch.where(retry,logits.masked_fill(~allowed,-torch.inf).argmax(1),base)
        tape=torch.stack((gid,t,q[:,3],base,pick,pick,torch.zeros_like(gid),proposal,request>=0,retry,
                         live[rows,pick],self.duration[gid],old,request),1).int().cpu().numpy()
        self.tape.append(tape[(head[:,0]%2==head[:,1])&(head[:,8]==0)])
        return tape[:,[4,13]].copy()

    def seal(self,path):
        runs={r["id"]:r for r in map(json.loads,(path/"arena/games.jsonl").open())}
        choices={j:r["ballot"] for j,r in runs.items() if r["ballot"]["requested"]}
        eligible=set()
        for j,v in choices.items():
            gate=v["complete"]==3 and v["positive"]>0 and v["negative"]==0
            if gate!=v["accepted"]:raise ValueError("different public admission rule")
            if gate:eligible.add(j)
        if len(choices)!=self.nominations:raise ValueError("missing ballot")
        data=np.concatenate(self.tape)
        q,x=[np.concatenate(w) for w in zip(*self.pivots)]
        actual=data[:,8]==1
        if int(actual.sum())!=len(choices):raise ValueError("missing action record")
        for r in data[actual]:
            j=r[0];v=choices[j]
            if v["initial"]!=r[3] or v["alternative"]!=r[13] or v["turn"]!=r[1]:
                raise ValueError("invalid nomination trace")
        vote=actual&np.isin(data[:,0],list(eligible))
        data[vote,4]=data[vote,13];data[vote,5]=data[vote,13]
        data[:,8]=vote.astype("i")
        # Retain original nominations and their verdicts separately. An
        # unexecuted bid is not evidence of having held any card.
        proposed=q[:,4].copy()
        q[~np.isin(q[:,0],list(eligible)),4]=0
        order=q[:,0].argsort(kind="stable")
        np.savez_compressed(path/"pins.npz",actions=data[:,:13],candidates=q[order],
                    state=x[order],nominations=proposed[order])
        save(path/"ballots.json",dict(requested=len(choices),accepted=len(eligible),
            partial=sum(v["complete"]<3 for v in choices.values()),
            inconclusive=sum(v["complete"]==3 and v["tied"]==3 for v in choices.values())))
        print("BALLOT",len(choices),len(eligible),flush=True)
        return data,q[order],x[order]

