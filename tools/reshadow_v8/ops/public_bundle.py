"""Single-checkpoint public controller, first fitted on E214/223/228/233.

Use the operations directory as a script path, with the project on PYTHONPATH.
Instantiate DirectPolicy(file, bank, number_of_player_lanes, 'cuda') once.
One lane represents one *player's* memory in one game. Call step for every
decision (including forced moves and the opening), never for an imaginary
branch. reset(lane_ids) before assigning fresh games. Inputs are the same
pre-action visible tensors emitted by the engine's public extended stream.
No inverse search, post-game record, paired origin, future or solver input.
"""
from pathlib import Path
import argparse, json
import numpy as np
import torch

from tools.reshadow_v8.model import V8ModelConfig,ReshadowV8Model
from wave import (V8RuleBank,verify_rule_compatibility,sha,save,ROSTER,inputs,direct,
                  semantics,game_stream)
from latent_program import Motifs
from rolling_options import Rolling
from future_response import Response
from route_preference import Preference,describe
from episode_memory import encode_state,encode_act

VERSION="v8-public-controller-1"
def load(path,device):
    return torch.load(path,map_location=device,weights_only=True)

def package(c,bank):
    names=("init","actor","motif","response","preference")
    origins={k:sha(getattr(c,k)) for k in names}
    freeze=json.loads(c.protocol.read_text())
    if any(freeze[{"init":"weights","actor":"student"}.get(k,k)]!=origins[k] for k in names):
        raise ValueError("not the sealed direct lineup")
    if (freeze["generation"],freeze["mode"],freeze["blend"],freeze["adjust"])!=(c.generation,c.variant,c.blend,c.adjust):
        raise ValueError("mode revision")
    a,b,m,d,p=[load(getattr(c,k),"cpu") for k in names]
    verify_rule_compatibility(bank,None,ckpt_meta=a["meta"])
    verify_rule_compatibility(bank,None,ckpt_meta=b["meta"])
    if (a["config"]!=b["config"] or b["meta"]["mentor_base"]!=origins["init"] or
         any(q["actor"]!=origins["init"] or q["bank"]!=bank.rules_hash for q in (m,d,p)) or
         p["response"]!=origins["response"]):
        raise ValueError("mixed rules or encoder")
    delta={k:v for k,v in b["model_state"].items() if not torch.equal(a["model_state"][k],v)}
    if not delta or any(not k.startswith(("interaction.","action_proj.","opening_query.")) for k in delta):
        raise ValueError("unrecognized student changes")
    def module(w,fields):return {k:w[k] for k in fields.split()}
    q=dict(version=VERSION,rules=bank.rules_hash,roster=ROSTER,generation=c.generation,
           provenance=origins,contract=(16,52,172,24),config=a["config"],
           anchor=a["model_state"],student_delta=delta,blend=c.blend,adjust=c.adjust,
           motif=module(m,"width modes state scale weight"),response=module(d,"width state scale weight"),
           variant=c.variant,preference=dict(**module(p,"features width"),state=p["body"][c.variant]["model"]))
    # Excludes optimizer states, any examples, module pickles and file paths.
    torch.save(q,c.out/"public.pt")

def mount(model,state):
    model.load_state_dict(state,strict=True)
    return model.eval().requires_grad_(False)

class ProgramMemory(Rolling):
    """A public rolling posterior plus public history; explicit two-phase commit."""
    def __init__(self,payload,n,device="cuda"):
        d=payload["motif"]
        self.k=d["modes"]
        self.model=mount(Motifs(d["width"],self.k).to(device),d["state"])
        self.scale,self.weight=d["scale"],d["weight"]
        self.blend,self.adjust=payload["blend"],payload["adjust"]
        self.history=torch.zeros(n,4,self.k,device=device)
        self.clock=torch.full((n,4),-7,dtype=torch.long,device=device)
        f=payload["response"];p=payload["preference"]
        self.response=mount(Response(f["width"]).to(device),f["state"])
        self.forecast=mount(Preference(p["features"],p["width"]).to(device),p["state"])
        self.scene_scale=f["scale"];self.event_scale=f["weight"]
        self.h=torch.zeros(n,self.response.width,device=device)
    def reset(self,ids):
        self.h[ids]=0;self.clock[ids]=-7;self.history[ids]=0
    def inherit(self,to_ids,from_ids):
        for src in (self.history,self.clock,self.h):src[to_ids]=src[from_ids]
    def propose(self,ids,t,g,x,y,extra,pad,ep,raw):
        _,prior,conditional,ok=self.options(ids,t,g,x,y,extra,pad,ep,raw)
        e=x.size(1)
        state=encode_state(g,torch.cat((x,extra[:,:e]),2),ep)
        moves=encode_act(torch.cat((y,extra[:,e:]),2)).half().float()/self.event_scale
        scene=self.response.scene(state.half().float()/self.scene_scale)
        ctx=self.response.context(scene,self.h[ids])
        r,j=torch.where(~pad)
        predicted=describe(self.response,ctx[r],moves[r,j])
        bias=torch.zeros_like(raw,dtype=torch.float32)
        bias[r,j]=self.forecast(predicted)
        scores=(1-self.blend)*raw.float().masked_fill(pad,-1.e4)+self.blend*prior[:,:,2]+self.adjust*bias
        return scores.masked_fill(pad,-1.e4),(scene,moves,conditional,ok)
    def apply(self,ids,choice,keys):
        scene,moves,cond,ok=keys
        row=torch.arange(len(ids),device=ids.device)
        b=self.response.event(moves[row,choice])
        _,mem=self.response.recall(torch.cat((scene,b),1)[:,None],self.h[ids][None])
        self.h[ids]=mem[0]
        self.commit(ids,choice,cond,ok)

class DirectPolicy:
    def __init__(self,path,bank,n,device="cuda"):
        p=load(path,device)
        if (p["version"]!=VERSION or p["rules"]!=bank.rules_hash or p["roster"]!=ROSTER or
            tuple(p["contract"])!=(16,52,172,24)):raise ValueError("controller/engine mismatch")
        cfg=V8ModelConfig(**p["config"])
        self.anchor=mount(ReshadowV8Model(cfg).to(device),p["anchor"])
        self.actor=mount(ReshadowV8Model(cfg).to(device),{**p["anchor"],**p["student_delta"]})
        self.program=ProgramMemory(p,n,device)
        self.h=torch.zeros(n,cfg.d_model,device=device)
        self.device=device
    def reset(self,ids):
        self.h[ids]=0;self.program.reset(ids)
    @torch.inference_mode()
    def step(self,ids,t,g,x,y,ep,pad,extra,controlled=None):
        if ids.unique().numel()!=len(ids) or pad.all(1).any():raise ValueError("non-unique or empty")
        raw,m,ctx=direct(self.anchor,g,x,y,ep,pad,self.h[ids])
        self.h[ids]=m
        action=raw.masked_fill(pad,-torch.inf).argmax(1)
        valid=(t>0)&((~pad).sum(1)>1)
        if controlled is not None:valid&=controlled
        k=torch.where(valid)[0]
        if len(k):
            q,_=self.actor.public_actions(ctx[k],y[k],legal_pad_mask=pad[k],with_pairs=False,
                                        global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
            scores,keys=self.program.propose(ids[k],t[k],g[k],x[k],y[k],extra[k],pad[k],ep[k],q.to(raw.dtype))
            winner=scores.argmax(1)
            self.program.apply(ids[k],winner,keys)
            action[k]=winner
        return action

def run(c):
    from public_champion import Match
    torch.set_num_threads(1)
    c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    package(c,bank)
    model=DirectPolicy(c.out/"public.pt",bank,c.count*4)
    n=c.count*2
    seat=(np.arange(n)//2)%2
    active=np.arange(n)%2==0
    orig=Match(c,bank,seat,active)
    seat=torch.as_tensor(seat,device="cuda")
    active=torch.as_tensor(active,device="cuda")
    tab=c.out/"semantics.bin";semantics(tab,bank)
    guide=c.out/"guide.bin"
    np.stack((seat.cpu().numpy(),np.full(n,5),np.zeros(n),np.full(n,255)),1).astype("u1").tofile(guide)
    cnt=[0,0,0]
    @torch.inference_mode()
    def same(step,head,slab,e,a):
        x=orig(step,head,slab,e,a)[:,0]
        width=16+52*e+172*a
        g,h,y,ep,pad,q=inputs(head,slab[:,:width],e,a,"cuda")
        gid,who,t=q[:,0].long(),q[:,1].long(),q[:,4].long()
        extra=slab[:,width:width+24*(e+a)].view(len(q),e+a,24).to("cuda")
        use=(who==seat[gid])&active[gid]
        p=model.step(2*gid+who,t,g,h,y,ep,pad,extra,use)
        if not np.array_equal(x,p.cpu().numpy()):raise ValueError("changed action after export")
        cnt[0]+=len(q);cnt[1]+=int((use&(t>0)&(q[:,3]>1)).sum());cnt[2]+=int((use&(t==0)).sum())
        return torch.stack((p,torch.full_like(p,-1)),1).int().cpu().numpy()
    def report(out,rows,done,total,t):
        save(c.job/"public.json",dict(phase="eval",generation=c.generation,roots=done,requested=total,steps=rows))
    # Fresh dry run: checks the boundary, not a strength score.
    _,timing=game_stream(c.out/"arena",bank,tab,c.seed,c.count,n,3,"online",same,report,guide=guide,details=True,
                 reserve=True,compact=True,yoked=True,opening_chance=True,turn_critic=True,critic_train=False)
    if not cnt[1] or cnt[2]!=c.count:raise ValueError("export fixture")
    receipt=dict(split="packaging only",seed=c.seed,generation=c.generation,controller=sha(c.out/"public.pt"),
         size=(c.out/"public.pt").stat().st_size,matching_actions=cnt[0],new_policy_menus=cnt[1],
         openings=cnt[2],runtime=sha(__file__),source_manifest=sha(c.protocol),timing=timing)
    save(c.out/"summary.json",receipt);print(receipt,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=c.generation,roots=n,requested=n,steps=cnt[0]))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","bank","actor","motif","preference","response","protocol"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("blend","adjust"):p.add_argument("--"+k,type=float,required=True)
    p.add_argument("--variant",choices=("single","plan"),required=True)
    p.add_argument("--reference",default="anchor")
    for k in ("seed","count","generation"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
