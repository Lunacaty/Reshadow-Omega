"""R136. Freeze E260 plus the E480 relay into ONE private inference actor.
It accepts only an actual seat's visible menu and explicit past memory.
No solver, teacher, rival, interpreter, sample trajectory or optimizer in the .ts.
"""
from pathlib import Path
import json, argparse
import torch
from torch import nn
import numpy as np
from wave import (V8RuleBank,save,sha,semantics,game_stream,inputs,ROSTER)
from public_bundle import DirectPolicy,load
from episode_memory import encode_state,encode_act
from route_preference import describe


class Portable(nn.Module):
    def __init__(self,actor):
        super().__init__()
        self.anchor=actor.anchor
        self.player=actor.actor
        p=actor.program
        self.motifs=p.model;self.responses=p.response;self.preference=p.forecast
        for name in ("scale","weight","event_scale","scene_scale"):
            self.register_buffer(name,getattr(p,name))
        self.register_buffer("slot",torch.arange(4))
        self.mix=p.blend;self.bias=p.adjust
        self.channels=p.k
        self.rc=p.response.width
        self.features=actor.anchor.cfg.d_model
        self.width=self.features+self.rc+4*self.channels+4

from finish_sequence import Finish
from suffix_event import Route,combine
from suffix_free import Pilot
from public_bundle import mount

class Relay(Portable):
    def __init__(self,actor,ending,extra):
        super().__init__(actor)
        self.width+=2
        self.ending=mount(Finish(ending["width"]),ending["state"])
        self.correction=nn.ModuleList(mount(Route(),st)for st in extra["weights"])
        self.bound=float(extra["cut"])
        self.register_buffer("offset",extra["center"])
        self.register_buffer("spread",extra["std"])
    def start(self,n):
        m=torch.zeros(n,self.width)
        m[:,-6:-2]=-7
        m[:,-2]=-1
        return m

    def forward(self,g,x,y,ep,pad,t,memory):
        # Shapes: global[B,16], entity[B,E,76], action[B,A,196],
        # entity padding[B,E], action padding[B,A], turn[B], history[B,H].
        active_turn=memory[:,-2].long()
        closed=memory[:,-1]>0
        memory=memory[:,:-2]
        state=x[:,:,:52]
        menu=y[:,:,:172]
        n=self.features;d=self.rc
        mem=memory[:,:n]
        last=memory[:,n:n+d]
        history=memory[:,n+d:-4].reshape(-1,4,self.channels)
        clock=memory[:,-4:].long()
        seq,h=self.anchor.state_encoder(g,state,entity_pad_mask=ep,prev_memory=mem)
        view=seq[:,0,:]
        base,_=self.anchor.public_actions(view,menu,legal_pad_mask=pad,with_pairs=False,
                         global_vec=g,entity_feats=state,entity_pad_mask=ep)
        focal,_=self.player.public_actions(view,menu,legal_pad_mask=pad,with_pairs=False,
                         global_vec=g,entity_feats=state,entity_pad_mask=ep)
        live=(t>0)&((~pad).sum(1)>1)
        scene=encode_state(g.half().float(),x.half().float(),ep)/self.scale
        action=encode_act(y.half().float())/self.weight
        z=self.motifs
        s=z.scene(scene);a=z.item(action)
        prior=z.prior(s).log_softmax(1)
        refresh=(self.slot[None]==(t%4)[:,None])&(clock!=t[:,None])
        clock_now=torch.where(refresh,t[:,None],clock)
        hypotheses=torch.where(refresh[:,:,None],prior[:,None],history)
        dt=t[:,None]-clock_now
        ok=(dt>=0)&(dt<=3)
        pre=s[:,None].expand_as(a)
        common=z.shared(torch.cat((pre,a,pre*a),-1))
        neutral=z.policy(common).squeeze(-1).masked_fill(pad,-1.e4)
        q=z.age(dt.clamp(0,3))[:,:,None]
        shape=z.intent(torch.cat((common[:,None].expand(-1,4,-1,-1),a[:,None]*q,pre[:,None]*q),3))
        joint=(neutral[:,None,:,None]+(shape-shape.mean(-1,keepdim=True)))
        conditional=joint.masked_fill(pad[:,None,:,None],-1.e4).log_softmax(2)
        combined=torch.logsumexp(conditional+hypotheses[:,:,None],3)
        motif=torch.logsumexp(combined.masked_fill(~ok[:,:,None],-1.e4),1)-ok.sum(1,keepdim=True).float().log()
        model=self.responses
        observation=encode_state(g,x,ep)
        known=model.scene(observation.half().float()/self.scene_scale)
        context=model.context(known,last)
        available=encode_act(y).half().float()/self.event_scale
        # Flatten every menu to allow multiple differently sized games in one call.
        candidate=available.reshape(-1,190)
        states=context[:,None,:].expand(-1,available.shape[1],-1).reshape(-1,self.rc)
        favor=self.preference(describe(model,states,candidate)).reshape_as(focal)
        raw=(1-self.mix)*focal+self.mix*motif+self.bias*favor
        logits=torch.where(live[:,None],raw,base).masked_fill(pad,-torch.inf)
        play=logits.argmax(1)

        logits=logits.masked_fill(pad,-1.e4)
        motion,proof,_,_=self.ending(g.float(),state.float(),menu.float(),view.float(),ep,pad)
        route=motion[:,:,0].masked_fill(pad,-1.e4)
        repair=(logits+2.*motion[:,:,1]).masked_fill(pad,-1.e4)
        pair=route.softmax(1)*repair.softmax(1)
        win=pair.argmax(1)
        support=pair.gather(1,win[:,None]).squeeze(1).sqrt()
        same=route.argmax(1)==repair.argmax(1)
        judge=proof.sigmoid()
        lock=(judge[:,0]*support.sqrt()*(.35+.65*judge[:,1].sqrt())*(.6+.4*same.float()))>=.35
        ref=torch.where(live&lock,win,play)
        env=encode_state(g[:,:15].half().float(),state.half().float(),ep)
        opts=encode_act(menu.half().float())
        now=opts.gather(1,ref[:,None,None].expand(-1,1,166))
        item=torch.cat((env[:,None].expand(-1,opts.size(1),-1),now.expand_as(opts),opts),-1)
        start,keep,remain=combine(self.correction,((item-self.offset)/self.spread).clamp(-6,6))
        used=active_turn>=0
        allowed=~pad & (torch.ones_like(pad,dtype=torch.float32).scatter(1,ref[:,None],0.).bool())
        score=torch.where(used[:,None],keep,start).masked_fill(~allowed,-torch.inf)
        # A dummy row lets the graph also accept a single forced action.
        ranked=torch.cat((score,torch.full_like(score[:,:1],-torch.inf)),1)
        top,right=ranked.topk(2)
        vote=right[:,0].clamp_max(opts.size(1)-1)
        permit=live & (~closed) & ((~used)|(active_turn==t))
        accept=permit&(~lock)&(top[:,0]>top[:,1])&(top[:,0]>torch.where(used,self.bound-1.,self.bound))
        play=torch.where(accept,vote,ref)
        ending=remain.gather(1,vote[:,None]).squeeze(1)<0
        closed_next=closed | (permit&used&(~accept)) | (accept&ending)
        nextturn=torch.where(accept,t,active_turn)
        selected=conditional.gather(2,play[:,None,None,None].expand(-1,4,1,self.channels)).squeeze(2)
        posterior=torch.where(ok[:,:,None],(hypotheses+selected).log_softmax(2),hypotheses)
        move=available.gather(1,play[:,None,None].expand(-1,1,190)).squeeze(1)
        event=model.event(move)
        _,response=model.recall(torch.cat((known,event),1)[:,None],last[None])
        updated=torch.cat((response[0],posterior.flatten(1),clock_now.float()),1)
        changed=torch.where(live[:,None],updated,memory[:,n:])
        stage=torch.stack((nextturn.float(),closed_next.float()),1)
        return play,torch.cat((h,changed,stage),1),torch.stack((live&lock,accept),1)



def export(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    bank=V8RuleBank.from_json(c.bank);c.out.mkdir()
    protocol=json.loads((c.lineage/"protocol.json").read_bytes())
    origin=[sha(v)for v in (c.direct,c.finish,c.candidate)]
    if origin!=[protocol[k]for k in ("actor","finish","weights")]or protocol["bank"]!=bank.rules_hash:
        raise ValueError("not the frozen actors")
    if protocol["proposer"]!=sha(Path(__file__).with_name("suffix_free.py"))or protocol["policy_kernel"]!=sha(Path(__file__).with_name("suffix_event.py")):raise ValueError("inference revision changed")
    base=DirectPolicy(c.direct,bank,1,"cpu")
    graph=Relay(base,load(c.finish,"cpu"),load(c.candidate,"cpu")).eval()
    record=dict(contract="public-relay-136",files=origin,rules=bank.rules_hash,roster=ROSTER,
        H=graph.width,initial="zeros; memory[:,-6:-2]=-7; memory[:,-2]=-1",
        input=["g[B,16]","public entities[B,E,76]","actions[B,A,196]","entity padding[B,E]",
            "action padding[B,A]","turn[B]","memory[B,H]"],
        dtype="CPU float32; padding bool with True=padding; turn int64, zero for mulligan",
        extra="52+24 and 172+24 public features, same semantics as Wave",
        output=["selected[B]","memory[B,H]","flags[B,2] - terminal lock; learned relay"],
        state="Per match per seat. Include forced moves and mulligans. Only call on real public menus.")
    path=c.out/"policy.ts"
    args=(torch.zeros(3,16),torch.zeros(3,5,76),torch.zeros(3,4,196),
          torch.zeros(3,5,dtype=torch.bool),torch.zeros(3,4,dtype=torch.bool),torch.tensor([1,3,0]),graph.start(3))
    trace=torch.jit.trace(graph,args,strict=False,check_trace=False)
    frozen=torch.jit.freeze(trace.eval(),optimize_numerics=False)
    torch.jit.save(frozen,str(path),_extra_files={"contract.json":json.dumps(record)})
    meta={"contract.json":""}
    restored=torch.jit.load(str(path),map_location="cpu",_extra_files=meta).eval()
    if json.loads(meta["contract.json"])!=record:raise ValueError("no inference contract")
    n=c.count*2;owner=(np.arange(n)//2)%2
    guide=c.out/"guide.bin"
    np.stack((owner,np.full(n,5),np.zeros(n),np.full(n,255)),1).astype("u1").tofile(guide)
    states=graph.start(n)
    c.public_futures=True;c.mode="direct"
    ref=Pilot(c,bank,owner,np.ones_like(owner,dtype=bool),np.arange(n)%4)
    orders=set();tally=dict(opening=0,chosen=0,changed=0,illegal=0,forced=0,locks=0,relays=0)
    @torch.inference_mode()
    def step(num,head,slab,e,a):
        gold=ref(num,head,slab,e,a)
        width=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:width],e,a,"cpu")
        gid=q[:,0].long();t=q[:,4].long();me=q[:,1].long()==(gid//2)%2
        ids=gid[me]
        if not len(ids):return gold
        ex=slab[:,width:width+24*(e+a)].view(len(q),e+a,24)
        xx=torch.cat((x[me],ex[me,:e]),2);yy=torch.cat((y[me],ex[me,e:]),2)
        selected,next_state,flags=restored(g[me],xx,yy,ep[me],pad[me],t[me],states[ids])
        if not torch.isfinite(next_state).all():raise ValueError("invalid state")
        tally["changed"]+=int(np.sum(selected.numpy()!=gold[me.numpy(),0]))
        tally["illegal"]+=int(((selected<0)|(selected>=q[me,3])).sum())
        tally["opening"]+=int((t[me]==0).sum());tally["forced"]+=int((q[me,3]==1).sum())
        tally["chosen"]+=int(((q[me,3]>1)&(t[me]>0)).sum())
        tally["locks"]+=int(flags[:,0].sum());tally["relays"]+=int(flags[:,1].sum())
        states[ids]=next_state;orders.add((len(ids),e,a));return gold
    tab=c.out/"semantics.bin";semantics(tab,bank)
    def status(out,rows,done,n,t):
        save(c.job/"public.json",dict(generation=78,phase="export",roots=done,requested=n,steps=rows,workers=1))
    _,timing=game_stream(c.out/"arena",bank,tab,c.seed,c.count,n,1,"online",step,status,guide=guide,
                details=True,reserve=True,compact=True,yoked=True,opening_chance=True,turn_critic=True,critic_train=True)
    valid=(tally["opening"]==n and tally["changed"]==0 and tally["illegal"]==0 and tally["relays"]>0 and
           tally["locks"]>0 and len(orders)>10 and tally["relays"]==sum(len(v)for v in ref.choices))
    result=dict(version="public-relay-136",tally=tally,shapes=len(orders),valid=bool(valid),timing=timing,
        sources=origin,model=sha(path),size=path.stat().st_size,seed=c.seed)
    save(c.out/"audit.json",result);print("PORTABLE",result,flush=True)
    if not valid:raise ValueError("parity failed")
    save(c.out/"contract.json",record);save(c.out/"summary.json",result)
    save(c.job/"public.json",dict(generation=78,phase="done",roots=n,requested=n,steps=timing["rows"],workers=1))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","finish","candidate","lineage","bank"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    p.add_argument("--count",type=int,default=56);p.add_argument("--seed",type=int,default=662502701)
    export(p.parse_args())
