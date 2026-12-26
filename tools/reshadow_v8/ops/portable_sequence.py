"""Compile a public, search-free sequence controller into one read-only, stateless torch module.

Runtime dependency: torch.jit.load(file, map_location='cpu') only. The caller
owns one memory row per game and seat. The graph reads the public wave tensors,
returns a legal choice and the next memory row, and never touches the game tree.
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

from tools.reshadow_v8.model import V8ModelConfig,ReshadowV8Model
from public_bundle import ProgramMemory,mount,VERSION
from finish_sequence import Finish,decode
from wave import direct
REVISION="v8-public-controller-with-sequence-2"

def package(c,bank):
    recipe=json.loads(c.protocol.read_text())
    d=load(c.direct,"cpu")
    f=load(c.finish,"cpu")
    if not (recipe["actor"]==sha(c.direct) and recipe["candidate"]==sha(c.finish)
        and recipe["variant"]==2 and recipe["recipe"]==.35 and recipe["solver"]==0
        and recipe["bank"]==bank.rules_hash==d["rules"] and
        recipe["weights"]==f["base"]==d["provenance"]["init"] and
        recipe["engine"]==sha("bin/DeckSearch.dll") and d["version"]==VERSION and
        f["source"]==sha(Path(__file__).with_name("finish_sequence.py"))):
        raise ValueError("deployed lineup mismatch")
    d.update(version=REVISION,seal=sha(c.protocol),direct=sha(c.direct),finish=sha(c.finish),
         converter=sha(__file__),threshold=.35,
         closure={k:f[k] for k in ("kind","base","width","state","source")})
    dst=c.out/"public.pt"
    torch.save(d,dst)
    return dst

class PublicSequence(DirectPolicy):
    """One raw deployment file. Follows the same step/reset API as DirectPolicy."""
    def __init__(self,path,bank,n,device="cuda"):
        d=load(path,device)
        f=d["closure"]
        if (d["version"]!=REVISION or d["rules"]!=bank.rules_hash or d["roster"]!=ROSTER
           or tuple(d["contract"])!=(16,52,172,24) or d["threshold"]!=.35 or
           f["kind"]!="terminal-suffix-1" or f["base"]!=d["provenance"]["init"]):
            raise ValueError("policy revision or roster mismatch")
        cfg=V8ModelConfig(**d["config"])
        self.anchor=mount(ReshadowV8Model(cfg).to(device),d["anchor"])
        self.actor=mount(ReshadowV8Model(cfg).to(device),{**d["anchor"],**d["student_delta"]})
        self.program=ProgramMemory(d,n,device)
        self.h=torch.zeros(n,cfg.d_model,device=device)
        self.net=mount(Finish(f["width"]).to(device),f["state"])
        self.gate=d["threshold"]
        self.edits=0
        self.enabled=0
        self.device=device

    @torch.inference_mode()
    def step(self,ids,t,g,x,y,ep,pad,extra,controlled=None):
        if ids.unique().numel()!=len(ids) or pad.all(1).any():raise ValueError("non-unique or empty")
        raw,h,ctx=direct(self.anchor,g,x,y,ep,pad,self.h[ids])
        self.h[ids]=h
        action=raw.masked_fill(pad,-torch.inf).argmax(1)
        valid=(t>0)&((~pad).sum(1)>1)
        if controlled is not None:valid&=controlled
        k=torch.where(valid)[0]
        if len(k):
            q,_=self.actor.public_actions(ctx[k],y[k],legal_pad_mask=pad[k],with_pairs=False,
                                        global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
            scores,keys=self.program.propose(ids[k],t[k],g[k],x[k],y[k],extra[k],pad[k],ep[k],q.to(raw.dtype))
            prior=scores.argmax(1)
            end,_,_,merit,_,_=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],pad[k],scores)
            winner=torch.where(merit>=self.gate,end,prior)
            if self.device=="cpu":
                self.edits+=int((winner!=prior).sum());self.enabled+=int((merit>=self.gate).sum())
            self.program.apply(ids[k],winner,keys)
            action[k]=winner
        return action

class PortableSequence(nn.Module):
    def __init__(self,actor):
        super().__init__()
        self.close=actor.net
        self.gate=actor.gate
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
    def start(self,n):
        m=torch.zeros(n,self.width)
        m[:,-4:]=-7
        return m
    def forward(self,g,x,y,ep,pad,t,memory):
        # Shapes: global[B,16], entity[B,E,76], action[B,A,196],
        # entity padding[B,E], action padding[B,A], turn[B], history[B,H].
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
        # The terminal head may redirect the action *before* both memories
        # are committed. Its confidence depends only on the public menu.
        scores=raw.masked_fill(pad,-1.e4)
        m,forecast,_,_=self.close(g,state,menu,view,ep,pad)
        sequence=m[:,:,0].masked_fill(pad,-1.e4)
        repair=(scores+2*m[:,:,1]).masked_fill(pad,-1.e4)
        pair=sequence.softmax(1)*repair.softmax(1)
        confidence=pair.amax(1).sqrt().sqrt()
        agree=(sequence.argmax(1)==repair.argmax(1)).float()
        judge=forecast.sigmoid()
        merit=judge[:,0]*confidence*(.35+.65*judge[:,1].sqrt())*(.6+.4*agree)
        close=torch.where((merit>=self.gate)[:,None],pair,scores)
        # These are ranks, not calibrated cross-controller probabilities.
        logits=torch.where(live[:,None],close,base).masked_fill(pad,-torch.inf)
        play=logits.argmax(1)
        selected=conditional.gather(2,play[:,None,None,None].expand(-1,4,1,self.channels)).squeeze(2)
        posterior=torch.where(ok[:,:,None],(hypotheses+selected).log_softmax(2),hypotheses)
        move=available.gather(1,play[:,None,None].expand(-1,1,190)).squeeze(1)
        event=model.event(move)
        _,response=model.recall(torch.cat((known,event),1)[:,None],last[None])
        updated=torch.cat((response[0],posterior.flatten(1),clock_now.float()),1)
        return play,logits,torch.cat((h,torch.where(live[:,None],updated,memory[:,n:])),1)

def export(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    bank=V8RuleBank.from_json(c.bank)
    c.out.mkdir()
    public=package(c,bank)
    ref=PublicSequence(public,bank,4*c.count,"cpu")
    graph=PortableSequence(ref).eval()
    receipt=dict(contract="public-sequence-tensor-v2",source=sha(public),actor=sha(c.direct),finish=sha(c.finish),admission=.35,loader=sha(__file__),
          revision=sha("bin/DeckSearch.dll"),rules=bank.rules_hash,roster=ROSTER,
          memory_width=graph.width,initial_memory_tail_4=-7,initial_memory_rest=0,
          inputs=["g:f32[B,16]","current:f32[B,E,76]","legal:f32[B,A,196]","entity_pad:bool[B,E]",
                  "action_pad:bool[B,A]","own_turn:i64[B]","state:f32[B,H]"],
          outputs=["selected:i64[B]","ranking:f32[B,A] (argmax only)","next_state:f32[B,H]"],
          pad="True means padding; at least one valid row per legal menu.",
          opening="own_turn 0 for mulligan. Include every actor decision. Reset per game and per seat.",
          extension="public V8WaveEncoder fields followed by the corresponding 24-dimensional V8Reachability.Describe token",
          execution="CPU torch.jit.load under torch.inference_mode; keep one isolated memory per player and game")
    args=(torch.zeros(3,16),torch.zeros(3,5,76),torch.zeros(3,4,196),
          torch.zeros(3,5,dtype=torch.bool),torch.zeros(3,4,dtype=torch.bool),
          torch.tensor([1,3,0]),graph.start(3))
    path=c.out/"policy.ts"
    trace=torch.jit.trace(graph,args,strict=False,check_trace=False)
    module=torch.jit.freeze(trace.eval(),optimize_numerics=False)
    torch.jit.save(module,str(path),_extra_files={"contract.json":json.dumps(receipt)})
    files={"contract.json":""}
    restored=torch.jit.load(str(path),map_location="cpu",_extra_files=files).eval()
    if json.loads(files["contract.json"])!=receipt:raise ValueError("contract missing")
    states=graph.start(4*c.count)
    owner=(np.arange(2*c.count)//2)%2
    guide=c.out/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    seen=set();tally=dict(opening=0,chosen=0,forced=0,changed=0,illegal=0)
    @torch.inference_mode()
    def compare(step,head,slab,e,a):
        width=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:width],e,a,"cpu")
        j=q[:,0].long();player=q[:,1].long();t=q[:,4].long()
        me=player==(j//2)%2
        key=j*2+player
        extra=slab[:,width:width+24*(e+a)].view(len(q),e+a,24)
        original=ref.step(key,t,g,x,y,ep,pad,extra,me)
        row=torch.where(me)[0]
        if len(row):
            ids=key[row]
            tokens=torch.cat((x[row],extra[row,:e]),2)
            actions=torch.cat((y[row],extra[row,e:]),2)
            fresh,logits,updated=restored(g[row],tokens,actions,ep[row],pad[row],t[row],states[ids])
            states[ids]=updated
            seen.add((len(row),e,a))
            tally["opening"]+=int((t[row]==0).sum())
            tally["forced"]+=int((q[row,3]==1).sum())
            tally["chosen"]+=int(((t[row]>0)&(q[row,3]>1)).sum())
            tally["illegal"]+=int((fresh>=q[row,3]).sum())
            tally["changed"]+=int((fresh!=original[row]).sum())
            if not torch.isfinite(updated).all():raise ValueError("state drift")
            original[row]=fresh
        return torch.stack((original,torch.full_like(original,-1)),1).int().numpy()
    tab=c.out/"semantics.bin";semantics(tab,bank)
    def progress(out,rows,done,n,s):
        save(c.job/"public.json",dict(generation=6,phase="eval",roots=done,requested=n,steps=rows))
    _,timing=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.count*2,3,"online",compare,progress,
        guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
        turn_critic=True,critic_train=False)
    tally["closure_applied"]=ref.enabled;tally["closure_changed"]=ref.edits
    check=dict(sha=sha(public),raw_bytes=public.stat().st_size,tally=tally,shapes=len(seen),max_menu=max(t[-1] for t in seen),file=sha(path),
               elapsed=timing["seconds"],seed=c.seed,bytes=path.stat().st_size,split="runtime only")
    print("EXPORT",check,flush=True)
    save(c.out/"parity.json",check)
    if ref.edits<1 or tally["changed"] or tally["illegal"] or tally["opening"]!=2*c.count or len(seen)<10:
        raise ValueError("portable parity")
    save(c.out/"summary.json",check)
    save(c.out/"contract.json",receipt)
    save(c.job/"public.json",dict(generation=6,phase="done",roots=c.count*2,requested=c.count*2,steps=timing["rows"]))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","protocol"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("count","seed"):p.add_argument("--"+k,type=int,required=True)
    export(p.parse_args())
