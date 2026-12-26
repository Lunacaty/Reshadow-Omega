"""One policy across the initial menu and future public play opportunities.
The value of initial replacements is fit from real randomized outcomes. A
separate, experimental hold is proposed from utilization estimates only;
four complete natural branches measure the causal benefit (or harm).
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,load_v8_checkpoint,game_stream,inputs,direct,V8RuleBank,semantics,verify_rule_compatibility
from opening_fit import load,predict
from inventory_value import load_life

def situation(g,entity,ep,move):
    row=torch.arange(len(g),device=g.device)
    selfcard=entity[:,:,0]>0
    selfhand=selfcard&(entity[:,:,1]>0)&~ep
    scene=[g[:,1]*20,g[:,2]*20,g[:,3]*10,g[:,4]*10,g[:,8]*10,g[:,5]*2,
           move[:,8]*10,selfhand.float().sum(1)]
    for own in (True,False):
        mask=((entity[:,:,2]>0)&(selfcard==own)&~ep).float()
        scene.extend([mask.sum(1),*(10*(mask*entity[:,:,k]).sum(1) for k in (7,8)),
                      (mask*entity[:,:,13]).sum(1)])
    return move[:,36:68],entity[:,:,20:52],selfhand,torch.stack(scene,1)

class Live:
    def __init__(self,c,bank,seat,assignment):
        self.ref,self.meta=load_v8_checkpoint(c.init,"cuda");self.ref.eval()
        self.life=load_life(c.inventory,bank)
        self.gate=load(c.panel,c.inventory,bank,sha(c.init))
        if self.gate["budget"]!=c.budget:raise ValueError("mismatched policy")
        empirical=json.loads((c.base/"summary.json").read_text())
        if empirical["split"]!="train" or empirical["rules"]!=bank.rules_hash:raise ValueError("invalid reference")
        self.frequency=empirical["winning_end"]/empirical["rows"]
        self.seat=torch.as_tensor(seat,device="cuda").long()
        self.arm=torch.as_tensor(assignment,device="cuda").long()
        n=len(seat);self.mem=torch.zeros(2*n,self.ref.cfg.d_model,device="cuda")
        self.first=torch.ones(n,device="cuda",dtype=torch.bool)
        self.locked=torch.zeros(n,device="cuda",dtype=torch.bool)
        self.trace=[];self.requests=[]

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();actor=q[:,1].long();turn=q[:,4].long()
        key=2*j+actor
        scores,h,_=direct(self.ref,g,x,y,ep,pad,self.mem[key]);self.mem[key]=h
        logits=scores.masked_fill(pad,-torch.inf)
        base=logits.argmax(1)
        own=self.seat[j]==actor
        guided=own&(q[:,5]>=0)&(q[:,7]==1)
        proposal=torch.where(guided,q[:,5].long(),base)
        selected=proposal.clone();ticket=torch.full_like(j,-1)
        r=torch.arange(len(j),device="cuda")
        mark=torch.zeros(len(j),device="cuda")
        initial=own&self.first[j]
        if initial.any():
            ix=torch.where(initial)[0]
            if not (q[ix,3]==16).all() or (turn[ix]!=0).any():raise ValueError("expected real mulligan")
            ext=slab[:,end:-2*a].to("cuda").view(len(j),e+a,24)
            obj=torch.cat((x[ix],ext[ix,:e]),2);sets=torch.cat((y[ix,:16],ext[ix,e:e+16]),2)
            merit=predict(self.gate,self.life,obj.repeat_interleave(16,0),sets.flatten(0,1),g[ix].repeat_interleave(16,0)).view(-1,16)
            best,move=merit.max(1)
            gain=best-merit.gather(1,base[ix,None]).squeeze(1)
            active=(self.arm[j[ix]]&1)>0
            take=active&(gain>self.gate["threshold"])
            selected[ix]=torch.where(take,move,base[ix]);self.first[j[ix]]=False
            mark[ix]=gain
        info=slab[:,-2*a:].to("cuda").view(len(j),a,2).long()
        mask=info[:,:,0];live=info[:,0,1]
        main=(live>>20)>0;held=live&1023
        touch=mask[r,base]
        # Only the current action and today's legal menu bind the item.
        # The observed final-use likelihood is a proposal, never a label.
        can=own & ~guided & main & (q[:,3]>1) & (touch>0) & (y[r,base,0]>0)
        if can.any():
            ix=torch.where(can)[0];k=j[ix]
            features=situation(g[ix],x[ix],ep[ix],y[ix,base[ix]])
            law=self.life(*features).softmax(1)
            now=law[:,1];later=law[:,5::2].sum(1)
            closure=law[:,7::4].sum(1)
            fresh=~self.locked[k]
            renewal=(touch[ix]&held[ix])>0
            support=(closure>self.frequency)&(later>now)
            avoid=((mask[ix]&touch[ix,None])==0)&~pad[ix]
            alt=logits[ix].masked_fill(~avoid,-torch.inf).argmax(1)
            offer=support&(fresh|renewal)&avoid.any(1)
            fund=offer&((self.arm[k]&2)>0)
            selected[ix]=torch.where(fund,alt,base[ix])
            ticket[ix]=torch.where(fund&fresh,touch[ix],-1)
            self.locked[k]|=fund
            mark[ix]=closure
            self.requests.append(torch.cat((torch.stack((k,turn[ix],base[ix],alt,offer,fresh,fund),1).float(),
                               law,features[0],features[-1]),1).cpu().numpy())
        tape=torch.stack((j,actor,turn,q[:,3],base,selected,guided,initial,ticket,held,touch,mark),1).float().cpu().numpy()
        self.trace.append(tape[own.cpu().numpy()])
        return np.stack((tape[:,5],tape[:,8]),1).astype("i4")

def run(c):
    torch.set_num_threads(1);n=c.roots;b=4
    if n%544:raise ValueError("balanced training grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+8237);idx=np.arange(n)
    seat=(rng.permutation(272)[idx%272]+idx//272)%2
    save(root/"programs.json",dict(seat=seat.tolist()))
    guide=root/"guide.bin"
    np.stack((np.repeat(seat,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    live=Live(c,bank,np.repeat(seat,b),np.arange(n*b)%b)
    verify_rule_compatibility(bank,None,ckpt_meta=live.meta)
    save(root/"protocol.json",dict(split="train",branches=4,roots=n,seed=c.seed,actor=sha(c.init),panel=sha(c.panel),
         inventory=sha(c.inventory),bank=bank.rules_hash,budget=c.budget,bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),
         source=sha(__file__),programs=sha(root/"programs.json"),guide=sha(guide),
         scope="base / randomized-panel opening / lifecycle proposal / both, through real terminal"))
    def report(out,rows,done,requested,seconds,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=requested,steps=rows,workers=c.workers))
        print("LINK",done,requested,rows,round(seconds,1),flush=True)
    result,t=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",live,report,
                        branches=4,guide=guide,details=True,reserve=True,basket=True,origin=True)
    tape=np.concatenate(live.trace);requests=np.concatenate(live.requests)
    if live.first.any():raise ValueError("missing turn zero")
    j=tape[:,0].astype("i");first=tape[:,7]>0;change=(tape[:,4]!=tape[:,5])&(tape[:,6]==0)
    def count(mask):return np.bincount(j,weights=mask,minlength=n*b).reshape(n,b)
    opening=count(change&first);later=count(change&~first);hints=count(tape[:,6]>0)
    win=result[:,1].reshape(n,b)
    full=(win!=-1).all(1)
    reward=np.where(win==-2,.5,(win==seat[:,None]).astype("f"))
    data=root/"link.npz"
    np.savez_compressed(data,tape=tape,requests=requests,score=reward,known=win!=-1,opening=opening,later=later)
    if opening[:,::2].any() or later[:,:2].any():raise ValueError("intervention crossed control")
    def effect(q):
        valid=q&full;y=reward[valid]
        v=y[:,1:]-y[:,:1];extra=y[:,3]-y[:,1]-y[:,2]+y[:,0]
        return dict(n=len(y),wins=(y==1).sum(0).tolist(),draws=(y==.5).sum(0).tolist(),
              positive=(v>0).sum(0).tolist(),negative=(v<0).sum(0).tolist(),gain=v.sum(0).tolist(),
              interaction=float(extra.sum()),combined_only=int(((y[:,3]==1)&(y[:,:3]==0).all(1)).sum()),
              reverse=int(((y[:,3]==0)&(y[:,:3]==1).all(1)).sum()))
    s=dict(n=n*b,games=n*b,complete=int(full.sum()),unknown=int((win==-1).sum()),effects=effect(full),
        at_both=effect((opening[:,3]>0)&(later[:,3]>0)),opening=(opening>0).sum(0).tolist(),
        late=(later>0).sum(0).tolist(),assist=(hints>0).sum(0).tolist(),
        timing=t,receipt=sha(root/"arena/games.jsonl"),archive=sha(data))
    save(root/"summary.json",s)
    print("SEALED",s["effects"],s["opening"],s["late"],flush=True)
    report(result,t["rows"],n*b,n*b,t["seconds"],"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("init","panel","inventory","bank","base","job","out"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("roots","seed","budget","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

