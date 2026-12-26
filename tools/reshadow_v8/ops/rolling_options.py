"""A belief over plans starts at each actual turn. Update each belief
only with actions that the policy actually played in its own lane.
Factorial ablation: same opening with anchor only, posterior reset each
move, reset each turn, and a causal four-turn mixture. Zero search.
"""
from latent_program import Motifs
from episode_memory import encode_state,encode_act
from pathlib import Path
import json,argparse
import numpy as np
import torch
from wave import sha,save,game_stream,direct,inputs,V8RuleBank,load_v8_checkpoint,verify_rule_compatibility,semantics


class Rolling:
    def __init__(self,c,bank,n):
        w=torch.load(c.motif,map_location="cuda",weights_only=True)
        if (w["kind"]!="latent-program-v1" or w["source"]!=sha(Path(__file__).with_name("latent_program.py"))
           or w["actor"]!=sha(c.init) or w["bank"]!=bank.rules_hash):raise ValueError("wrong motif")
        self.k=w["modes"]
        self.model=Motifs(w["width"],self.k).cuda().eval();self.model.load_state_dict(w["state"])
        self.history=torch.zeros(n,4,self.k,device="cuda")
        self.clock=torch.full((n,4),-7,device="cuda",dtype=torch.long)
        self.scale=w["scale"];self.weight=w["weight"]
        self.blend=c.blend
    def options(self,ids,t,g,x,y,f,pad,ep,anchor):
        # f is the visible extension already supplied by the engine.
        r=torch.arange(len(ids),device=t.device)
        e=x.size(1)
        state=encode_state(g.half().float(),torch.cat((x,f[:,:e]),2).half().float(),ep)/self.scale
        menu=encode_act(torch.cat((y,f[:,e:]),2).half().float())/self.weight
        s=self.model.scene(state);a=self.model.item(menu);prior=self.model.prior(s).log_softmax(1)
        now=t%4;open_new=self.clock[ids,now]!=t
        self.history[ids[open_new],now[open_new]]=prior[open_new]
        self.clock[ids[open_new],now[open_new]]=t[open_new]
        dt=t[:,None]-self.clock[ids]
        ok=(dt>=0)&(dt<=3)
        # Factor common state and action encodings out of the four horizons.
        # Shared action likelihoods condition each actual prefix independently.
        old=self.history[ids];L=len(ids);A=pad.size(1)
        pre=s[:,None].expand_as(a)
        common=self.model.shared(torch.cat((pre,a,pre*a),-1))
        neutral=self.model.policy(common).squeeze(-1).masked_fill(pad,-1.e4)
        q=self.model.age(dt.clamp(0,3))[:,:,None]
        shape=self.model.intent(torch.cat((common[:,None].expand(-1,4,-1,-1),a[:,None]*q,pre[:,None]*q),3))
        score=neutral[:,None,:,None]+(shape-shape.mean(-1,keepdim=True))
        conditional=score.masked_fill(pad[:,None,:,None],-1.e4).log_softmax(2)
        joint=torch.logsumexp(conditional+old[:,:,None],3)
        start=torch.logsumexp(conditional[r,now]+prior[:,None],2)
        within=joint[r,now]
        full=torch.logsumexp(joint.masked_fill(~ok[:,:,None],-1.e4),1)-ok.sum(1,keepdim=True).float().log()
        policies=torch.stack((start,within,full),2)
        # A single shared mixing parameter for the three ablations.
        mix=(1-self.blend)*anchor.masked_fill(pad,-1.e4)[:,:,None]+self.blend*policies
        baseline=anchor.masked_fill(pad,-1.e4).argmax(1)
        choices=torch.cat((baseline[:,None],mix.masked_fill(pad[:,:,None],-1.e4).argmax(1)),1)
        return choices,policies,conditional,ok
    def commit(self,ids,picked,conditional,ok):
        r=torch.arange(len(ids),device=ids.device)
        selected=conditional[r,:,picked,:]
        old=self.history[ids]
        self.history[ids]=torch.where(ok[:,:,None],(old+selected).log_softmax(2),old)

class Playing:
    def __init__(self,c,bank,seats):
        self.agent,meta=load_v8_checkpoint(c.init,"cuda")
        self.actor,source=load_v8_checkpoint(c.actor,"cuda")
        verify_rule_compatibility(bank,None,ckpt_meta=meta)
        verify_rule_compatibility(bank,None,ckpt_meta=source)
        if source["mentor_base"]!=sha(c.init):raise ValueError("parent")
        if any(not torch.equal(v,self.actor.state_encoder.state_dict()[k])
                for k,v in self.agent.state_encoder.state_dict().items()):raise ValueError("recurrent encoder")
        self.actor.eval();self.agent.eval()
        self.seat=torch.as_tensor(seats,device="cuda").long()
        n=len(seats);d=self.agent.cfg.d_model
        self.memory=torch.zeros((n*2,d),device="cuda")
        self.plans=Rolling(c,bank,n)
        self.opening=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.chunks=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j,seat,turn=q[:,0].long(),q[:,1].long(),q[:,4].long()
        key=2*j+seat
        before,h,ctx=direct(self.agent,g,x,y,ep,pad,self.memory[key])
        self.memory[key]=h
        own=self.seat[j]==seat
        base=before.masked_fill(pad,-torch.inf).argmax(1)
        start=own&(turn==0)&(self.opening[j]<0)
        self.opening[j[start]]=base[start]
        many=own&(turn>0)&(q[:,3]>1)
        ix=torch.where(many)[0]
        scores=before.clone()
        if len(ix):
            alt,_=self.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                              global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            scores[ix]=alt.to(scores.dtype)
            base[ix]=alt.masked_fill(pad[ix],-torch.inf).argmax(1)
        choice=base.clone()
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("assistant leaked")
        if len(ix):
            extra=slab[:,end:].view(len(j),e+a,24).to("cuda")[ix]
            i=j[ix];r=torch.arange(len(i),device=j.device)
            picks,prior,options,ok=self.plans.options(i,turn[ix],g[ix],x[ix],y[ix],extra,pad[ix],ep[ix],scores[ix])
            play=picks[r,i%4];choice[ix]=play
            self.plans.commit(i,play,options,ok)
            slots=~pad[ix];visible=~ep[ix]
            header=torch.cat((torch.stack((i,turn[ix],visible.sum(1),slots.sum(1),
                base[ix],play,ok.sum(1)),1),picks),1)
            host=lambda z:z.half().cpu().numpy()
            self.chunks.append((header.int().cpu().numpy(),host(g[ix]),host(ctx[ix]),
               host(x[ix][visible]),host(y[ix][slots]),host(scores[ix][slots]),host(extra[:,e:][slots]),
               host(extra[:,:e][visible]),host(prior[slots])))
        return choice.int().cpu().numpy()

    def seal(self,root):
        h,g,ctx,x,y,p,ye,xe,prior=map(np.concatenate,zip(*self.chunks));self.chunks.clear()
        if (not all(np.isfinite(v).all() for v in (g,ctx,x,y,p,ye,xe,prior))
          or h[:,2].sum()!=len(x) or h[:,3].sum()!=len(y) or np.any(h[:,5]>=h[:,3])
          or not np.array_equal(h[:,5],h[np.arange(len(h)),7+h[:,0]%4])
          or not np.array_equal(h[:,4],h[:,7])):raise ValueError("record mismatch")
        path=root/"public.npz";np.savez_compressed(path,h=h,g=g,a=ctx,x=x,y=y,p=p,ye=ye,xe=xe,prior=prior)
        active=h[:,0]%4
        def stats(test):
            ids=h[test,0]
            return dict(changes=len(ids),games=len(np.unique(ids)))
        return dict(file=sha(path),rows=len(h),menus=len(y),
            edits=[stats((active==k)&(h[:,4]!=h[:,5])) for k in range(4)],
            dependence=[stats((active==k)&(h[:,6]>1)&(h[:,10]!=h[:,9])) for k in range(4)])

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    if c.count%544 or c.count<544:raise ValueError("incomplete roster grid")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+18911)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*4
    seats=np.repeat(seat,4)
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=4,roots=c.count,actor=sha(c.actor),
        init=sha(c.init),hands="G81",lines=0,schema="rolling-plan-1",bank=bank.rules_hash,
        blend=c.blend,network=sha(c.motif),bridge=sha("wave.py"),code=sha(__file__),
        engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json"),
        factors=["actor","fresh","within-turn","across-turns"]))
    learner=Playing(c,bank,seats)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=3,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("ROLLING",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=4,details=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,4)
    winner=result[:,1].reshape(c.count,4)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    values=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))
    rows=values[ok]
    def compare(left,right):
        diff=rows[:,left]-rows[:,right]
        return dict(positive=int((diff>0).sum()),negative=int((diff<0).sum()),net=float(diff.sum()))
    def arms(i):
        mat=rows[:,i:i+4]
        return dict(arms=[compare(i+k,i) for k in range(1,4)],
                  recoverable=int(((mat[:,0]==0)&(mat.max(1)==1)).sum()),
                  vulnerable=int(((mat[:,0]==1)&(mat.min(1)==0)).sum()))
    stats=learner.seal(c.out)
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=rows.sum(0).tolist(),timing=t,trajectory=stats,
        vs_actor=arms(0),within_vs_fresh=compare(2,1),across_vs_within=compare(3,2),across_vs_fresh=compare(3,1)))
    print("SEALED",int(ok.sum()),rows.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","actor","bank","motif"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--blend",type=float,required=True)
    run(p.parse_args())
