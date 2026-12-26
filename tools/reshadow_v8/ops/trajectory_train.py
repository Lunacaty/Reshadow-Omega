"""On-policy V8 trajectory update. Zero intermediate rewards, no decks/IDs to policy.
The exploration vector is independent of cards, turns and outcome. It is either
persistent for an episode/seat or redrawn at each step. Frozen representation
phase: causal state encoding, original plan heads, rules and memory are fixed.
The direct query, action projection, public interaction and a training-only baseline are updated.
Optional siblings share just the draw and seat. Their learned policies do not see
one another. Only *after* the game can an independent sibling return serve as
a control variate. The opponent is the current round's frozen greedy policy.
"""
from __future__ import annotations
from pathlib import Path
from wave import sha,save,semantics,game_stream,V8RuleBank,load_v8_checkpoint,verify_rule_compatibility,inputs
from tools.reshadow_v8.train_v8 import save_v8_checkpoint
import argparse,hashlib,json,math,os,time,shutil
import numpy as np
import torch
from tools.reshadow_v8.model import PublicInteraction
import torch.nn.functional as F
from torch import nn

class Value(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.value=nn.Sequential(nn.LayerNorm(d),nn.Linear(d,128),nn.GELU(),nn.Linear(128,1))
        nn.init.zeros_(self.value[-1].bias)
        nn.init.zeros_(self.value[-1].weight)
    def forward(self,x):return self.value(x).squeeze(-1).tanh()


def log_policy(net,ctx,legal,pad,eps,temperature,uniform,strength,g,entities,ep,balance=0.,raw=False):
    logits=net.public_actions(ctx,legal,legal_pad_mask=pad,with_pairs=False,global_vec=g,entity_feats=entities,entity_pad_mask=ep)[0]
    # Physical action roles and visible rule tokens; no action-kind bonus or manual reward.
    perturb=(legal*eps[:,None,:]).sum(-1)/legal.square().sum(-1).sqrt().clamp(min=1)
    z=((logits+strength*perturb)/temperature).masked_fill(pad,-1e4)
    if balance:
        # Correct for option multiplicity, not a prior on any named act. A
        # hundred legal variants must not be a hundred votes for a category.
        group=torch.where(legal[:,:,0]<0,8,legal[:,:,:8].argmax(-1))
        counts=z.new_zeros((len(z),9))
        counts.scatter_add_(1,group,(~pad).to(z.dtype))
        z=z-balance*counts.gather(1,group).clamp(min=1).log()
    dist=F.softmax(z,dim=-1)
    dist=(1-uniform)*dist+uniform*(~pad).float()/(~pad).sum(1,keepdim=True)
    lp=dist.clamp(min=1e-18).log().masked_fill(pad,-1e4)
    return (lp,logits) if raw else lp


class Experience:
    def __init__(self,net,critic,device,cfg,seed):
        self.net=net;self.critic=critic;self.device=device;self.cfg=cfg
        self.mem=torch.zeros(2*cfg.games,net.cfg.d_model,device=device)
        self.stream=torch.Generator(device=device).manual_seed(seed)
        self.explore=torch.Generator(device=device).manual_seed(seed+1001297)
        self.noise=torch.randn(2*cfg.games,172,generator=self.explore,device=device)
        self.rows=[];self.legal=[];self.visible=[];self.changes=0
        self.clock=[];self.before=[]
        self.temporal=None
        if cfg.noise in ("turn","pivot"):
            from temporal_noise import TemporalNoise
            self.temporal=TemporalNoise(cfg.noise,2*cfg.games,seed,device)
        if cfg.paired:
            # Sample the timing before any decisions or engine observations.
            # Alternate focal seats by draw and generation, not by deck or result.
            roots=cfg.games//2
            rng=np.random.default_rng(seed+872612)
            seats=(np.arange(roots)//272+seed+rng.permutation(272)[np.arange(roots)%272])%2
            threshold=rng.integers(0,cfg.prefix_max+1,size=roots)
            self.focal=torch.as_tensor(seats,device=device)
            self.threshold=torch.as_tensor(threshold,device=device)
            self.opportunities=torch.zeros(cfg.games,dtype=torch.long,device=device)
            self.interventions=[]
            if cfg.segments:
                from segment_pairs import Segments
                self.segments=Segments(cfg.games,seed,device)
    @torch.no_grad()
    def __call__(self,step,head,slab,e,a):
        cfg=self.cfg;device=self.device
        g,x,L,xm,lm,q=inputs(head,slab,e,a,device)
        key=2*q[:,0]+q[:,1]
        mem=self.mem[key]
        if cfg.encoder_lr:self.before.append(mem)
        seq,selfmem=self.net.state_encoder(g,x,prev_memory=mem,entity_pad_mask=xm)
        self.mem[key]=selfmem
        c=seq[:,0,:].contiguous()
        v=self.critic(c)
        eps=(self.temporal(key,q[:,4]) if self.temporal is not None else
             self.noise[key] if cfg.noise=="episode" else
             torch.randn(len(head),172,generator=self.explore,device=device))
        lp,raw=log_policy(self.net,c,L,lm,eps,cfg.temperature,cfg.uniform,cfg.strength,g,x,xm,cfg.balance,True)
        self.visible.append((g.contiguous(),x.contiguous(),xm))
        if cfg.future:self.clock.append(head[:,4].copy())
        uniforms=torch.rand(len(head),1,generator=self.stream,device=device)
        idx=(lp.exp().cumsum(-1)<=uniforms).sum(-1).minimum(q[:,3].long()-1)
        if cfg.segments:
            idx,active=self.segments.choose(q,L,lm,raw,self.focal)
            self.interventions.append(active)
            lp=F.log_softmax(raw.masked_fill(lm,-torch.inf),-1)
        elif cfg.paired:
            gid=q[:,0].long(); pair=gid//2
            focal=q[:,1]==self.focal[pair]
            active=focal & (self.opportunities[gid]>=self.threshold[pair])
            self.opportunities[gid]+=(focal & (q[:,3]>1)).long()
            idx=torch.where(active,idx,raw.argmax(-1))
            self.interventions.append(active)
        prev=lp.gather(1,idx[:,None]).squeeze(1)
        # Ragged action storage. Use the CPU header to avoid a GPU sync per row.
        row,col=np.nonzero(np.arange(a)[None,:]<head[:,3:4])
        take=torch.as_tensor(row*a+col,device=device)
        self.legal.append(L.reshape(-1,172).index_select(0,take))
        self.rows.append((key.contiguous(),q[:,3].contiguous(),idx,prev,v,c,eps,lp.argmax(-1)))
        return idx.int().cpu().numpy()

    def seal(self,outcomes):
        cfg=self.cfg;device=self.device
        k,n,a,old,v,c,eps,greedy=[torch.cat(x) for x in zip(*self.rows)]
        legal=torch.cat(self.legal);self.rows.clear();self.legal.clear()
        width=max(x.shape[1] for _,x,_ in self.visible)
        g=torch.cat([x[0] for x in self.visible])
        ent=torch.cat([F.pad(x,(0,0,0,width-x.shape[1])) for _,x,_ in self.visible])
        ep=torch.cat([F.pad(x,(0,width-x.shape[1]),value=True) for _,_,x in self.visible])
        self.visible.clear()
        offsets=n.long().cumsum(0)-n
        # Label only after actual engine completion. The baseline sees no deck,
        # opponent hand, outcome, index or rollout stream. Unknowns have zero weight.
        winners=outcomes[:,1]; ids=k.cpu().numpy(); ok=winners[ids//2]!=-1
        targets=np.where(winners[ids//2]==-2,0,np.where(winners[ids//2]==ids%2,1,-1)).astype('f')
        vals=v.cpu().numpy();gae=np.zeros_like(targets)
        next_val=np.empty(2*len(winners),dtype='f')
        next_adv=np.zeros_like(next_val);seen=np.zeros(2*len(winners),dtype=bool)
        for i in range(len(ids)-1,-1,-1):
            sid=ids[i]
            boot=next_val[sid] if seen[sid] else targets[i]
            gae[i]=boot-vals[i]+cfg.lam*next_adv[sid]
            seen[sid]=True;next_val[sid]=vals[i];next_adv[sid]=gae[i]
        adv=.6*(targets-vals)+.4*gae
        eligible=ok&(n.cpu().numpy()>1)
        paired_stats={}
        if cfg.paired:
            # This code runs only after the engine has closed *all* games.
            # Non-focal / common prefix actions never enter the policy update.
            forked=torch.cat(self.interventions).cpu().numpy() & (n.cpu().numpy()>1)
            self.interventions.clear()
            siblings=(ids//2)^1
            other=winners[siblings]
            peer=np.where(other==-2,0,np.where(other==ids%2,1,-1)).astype("f")
            eligible &= forked & (other!=-1)
            adv=(1-cfg.pair_mix)*adv+cfg.pair_mix*(targets-peer)
            # A matched policy must see the exact same observation and menu up
            # to the first stochastic fork. Verify without using outcomes.
            first=np.full(cfg.games,len(ids),dtype=np.int64)
            np.minimum.at(first,ids[forked]//2,np.flatnonzero(forked))
            engaged=first<len(ids)
            okpair=(winners[0::2]!=-1)&(winners[1::2]!=-1)
            if ((engaged[0::2]!=engaged[1::2]) & okpair).any():
                raise RuntimeError("unmatched deterministic prefix")
            live=engaged[0::2] & engaged[1::2] & okpair
            ia=torch.as_tensor(first[0::2][live],device=device)
            ib=torch.as_tensor(first[1::2][live],device=device)
            if not len(ia) or not all(torch.equal(v[ia],v[ib]) for v in (g,ent,ep,n,k%2)):
                raise RuntimeError("fork actor observation mismatch")
            lengths=n[ia].long()
            row=torch.repeat_interleave(torch.arange(len(ia),device=device),lengths)
            shifts=lengths.cumsum(0)-lengths
            delta=torch.arange(len(row),device=device)-shifts[row]
            if not torch.equal(legal[offsets[ia[row]]+delta],legal[offsets[ib[row]]+delta]):
                raise RuntimeError("fork legal menu mismatch")
            paired_stats=dict(roots=cfg.games//2,known=int(okpair.sum()),forked=int(live.sum()),
                  different_first=int((a[ia]!=a[ib]).sum()),outcome_disagree=int(((winners[0::2]!=winners[1::2])&live).sum()),
                  same_prefix=True,eligible_rows=int(eligible.sum()))
            if cfg.segments:
                paired_stats.update(self.segments.report(winners,self.focal,live))
        if eligible.sum()<1024 or np.unique(targets[eligible]).size<2:raise ValueError("insufficient terminal play")
        adv=(adv-adv[eligible].mean())/max(.1,adv[eligible].std())
        idx=torch.as_tensor(np.flatnonzero(eligible),device=device)
        if int(offsets[-1]+n[-1])!=len(legal):raise ValueError("ragged offset mismatch")
        if not torch.isfinite(old).all():raise ValueError("nonfinite behavior")
        data=dict(idx=idx,obs=g,ent=ent,epad=ep,act=a,old=old,val=v,context=c,noise=eps,n=n,legal=legal,offsets=offsets,paired=paired_stats,
                    adv=torch.as_tensor(adv,device=device),target=torch.as_tensor(targets,device=device),
                    behavior_change=float((greedy[idx]!=a[idx]).float().mean()),
                    steps=len(k),baseline_mse=float(np.square(vals[eligible]-targets[eligible]).mean()))
        if cfg.segments:
            data["game"]=(ids//2).astype(np.int64)
        if cfg.encoder_lr:
            from causal_unroll import predecessor
            data["before"]=torch.cat(self.before)
            self.before.clear()
            data["prefix"]=torch.as_tensor(predecessor(ids,cfg.unroll),device=device)
        if cfg.future:
            from public_future import targets as future_targets
            data["public_delta"],data["future_mask"],data["future_n"]=future_targets(
                ids,np.concatenate(self.clock),ok,data)
        return data


def learn(net,critic,opt,data,cfg,seed,future=None,encoder_opt=None):
    aux_stats=[]
    device=data["idx"].device
    n=data["n"];ids=data["idx"].cpu().numpy()
    rng=np.random.default_rng(seed)
    sizes=n.cpu().numpy()[ids]
    buckets=np.ceil(np.log2(sizes)).astype("i")
    updates=0;maxerror=0;stats=[];halt=None
    actor=list(net.opening_query.parameters())+list(net.action_proj.parameters())
    params=actor+list(critic.parameters())+list(net.interaction.parameters())
    if encoder_opt is not None:
        from causal_unroll import replay
        params+=list(net.state_encoder.parameters())
    def forward(pick,width):
        ix=torch.as_tensor(pick,device=device)
        step=torch.arange(width,device=device)[None]
        pad=step>=n[ix,None]
        at=data["offsets"][ix,None]+step.masked_fill(pad,0)
        x=replay(net.state_encoder,ix,data) if encoder_opt is not None else data["context"][ix]
        feats=data["legal"][at]
        lp=log_policy(net,x,feats,pad,data["noise"][ix],cfg.temperature,cfg.uniform,cfg.strength,data["obs"][ix],data["ent"][ix],data["epad"][ix],cfg.balance)
        logprobs=lp.gather(1,data["act"][ix,None]).squeeze(-1)
        return ix,x,lp,logprobs-data["old"][ix]
    with torch.no_grad():
        for j in sorted(set(buckets)):
            part=ids[buckets==j]
            for start in range(0,len(part),cfg.batch):
                _,_,_,diff=forward(part[start:start+cfg.batch],2**int(j))
                maxerror=max(maxerror,float(diff.abs().max()))
    if maxerror>.006:raise RuntimeError(f"behavior mismatch {maxerror}")
    for epoch in range(cfg.passes):
        batches=[]
        for b in sorted(set(buckets)):
            part=rng.permutation(ids[buckets==b])
            width=2**int(b);step=min(cfg.batch,max(16,32768//width))
            for off in range(0,len(part),step):
                batches.append((part[off:off+step],width))
        rng.shuffle(batches)
        for pick,width in batches:
            ix,x,lp,diff=forward(pick,width)
            valid_scale=min(1,len(pick)/(cfg.batch*.6))
            ratio=diff.clamp(-8,8).exp()
            adv=data["adv"][ix]
            pg=-torch.minimum(ratio*adv,ratio.clamp(1-cfg.clip,1+cfg.clip)*adv).mean()
            entropy=-(lp.exp()*lp).sum(-1).mean()
            value=critic(x)
            mse=(value-data["target"][ix]).square().mean()
            approx_kl=((ratio-1)-diff).mean().detach()
            loss=valid_scale*(pg+.45*mse-cfg.entropy*entropy)
            if future is not None:
                aux=future.penalty(ix,data)
                loss=loss+valid_scale*cfg.future*aux
                future.opt.zero_grad(set_to_none=True)
                aux_stats.append(float(aux.detach()))
            if not torch.isfinite(loss):raise FloatingPointError("loss")
            if len(pick)>=cfg.batch//3 and float(approx_kl)>cfg.kl:
                halt=f"trust limit at pass {epoch+1}";break
            if encoder_opt is not None:encoder_opt.zero_grad(set_to_none=True)
            opt.zero_grad(set_to_none=True);loss.backward()
            norm=nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True)
            opt.step(); updates+=1
            if encoder_opt is not None:encoder_opt.step()
            if future is not None:
                nn.utils.clip_grad_norm_(future.parameters(),1.,error_if_nonfinite=True)
                future.opt.step()
            stats.append((float(loss.detach()),float(approx_kl),float(entropy.detach()),float(mse.detach()),float(norm),len(pick)))
        if halt:break
    if updates<1:raise RuntimeError("no on-policy updates")
    summary=np.average(np.array(stats)[:,:5],axis=0,weights=np.array(stats)[:,5])
    return dict(zip(("loss","kl","entropy","value_mse","grad_norm"),map(float,summary)))|dict(
        steps=data["steps"],nonforced=len(ids),updates=updates,stop=halt,max_logprob_error=maxerror,
        baseline_mse=data["baseline_mse"],behavior_change=data["behavior_change"],
        public_future=dict(rows=data["future_n"],loss=float(np.mean(aux_stats))) if future is not None else None)

def run():
    p=argparse.ArgumentParser()
    for k in ("job","out","bank","init"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--resume",type=Path)
    p.add_argument("--width",type=int,default=96)
    p.add_argument("--paired",action="store_true")
    p.add_argument("--segments",action="store_true",help="paired multi-turn preference learning, batch counts pairs")
    p.add_argument("--encoder-lr",type=float,default=0.)
    p.add_argument("--unroll",type=int,default=2)
    p.add_argument("--future",type=float,default=0.,help="auxiliary self-supervision only, leaves returns unchanged")
    p.add_argument("--prefix-max",type=int,default=24)
    p.add_argument("--pair-mix",type=float,default=.8)
    p.add_argument("--balance",type=float,default=0.)
    p.add_argument("--interaction-lr",type=float,default=.00034)
    p.add_argument("--noise",choices=("episode","step","turn","pivot"),required=True)
    p.add_argument("--first",type=int,default=2);p.add_argument("--rounds",type=int,default=4)
    p.add_argument("--seed",type=int,required=True)
    p.add_argument("--games",type=int,default=544);p.add_argument("--lanes",type=int,default=192)
    p.add_argument("--workers",type=int,default=4);p.add_argument("--batch",type=int,default=384)
    p.add_argument("--passes",type=int,default=2);p.add_argument("--lr",type=float,default=8e-5)
    p.add_argument("--temperature",type=float,default=1.15)
    p.add_argument("--strength",type=float,default=.65);p.add_argument("--uniform",type=float,default=.055)
    p.add_argument("--lam",type=float,default=.975);p.add_argument("--kl",type=float,default=.025)
    p.add_argument("--clip",type=float,default=.15);p.add_argument("--entropy",type=float,default=.002)
    a=p.parse_args()
    if a.games%272 or not(0<=a.uniform<.2) or a.games>2176 or min(a.rounds,a.first,a.temperature,a.lr)<=0:
        raise ValueError("wave schedule")
    if a.paired and (a.games%544 or a.games<544): raise ValueError("paired draw schedule")
    if a.segments and (not a.paired or a.future or a.encoder_lr or a.noise!="step" or a.batch<1):
        raise ValueError("segments require paired, step, a frozen encoder and a positive pair batch")
    if not 0<=a.prefix_max<=96 or not 0<=a.pair_mix<=1 or not 0<=a.balance<=1:
        raise ValueError("invalid intervention")
    if not 0<=a.future<=1:raise ValueError("invalid future coefficient")
    if not 0<=a.encoder_lr<=.0001 or not 1<=a.unroll<=8:raise ValueError("invalid memory training")
    if not torch.cuda.is_available():raise RuntimeError("CUDA required")
    torch.set_num_threads(1);torch.manual_seed(a.seed)
    torch.cuda.set_per_process_memory_fraction(.42)
    torch.set_float32_matmul_precision("highest")
    device="cuda"
    net,meta=load_v8_checkpoint(a.init,device); net.eval()
    bank=V8RuleBank.from_json(a.bank)
    verify_rule_compatibility(bank,None,ckpt_meta=meta)
    a.out.mkdir();table=a.out/"semantics.bin";semantics(table,bank)
    protocol={k:v for k,v in vars(a).items() if not isinstance(v,Path)}
    protocol.update(dict(source=sha(a.init),rules=bank.rules_hash,release=sha("files.sha256"),table=sha(table),
                         learner=sha(__file__),bridge=sha(Path(__file__).with_name("wave.py")),objective="terminal +/-1 draw 0, 0.6MC+0.4GAE; uncertain excluded",
                         frozen="encoder GRU, rules, plan generator and selector; direct query + action projection + interaction",
                         split="train only",temperature_eval=0))
    if a.segments:
        protocol.update(segment_source=sha(Path(__file__).with_name("segment_pairs.py")),
            objective="paired terminal preference over mean segment log ratios, frozen critic, unknowns and ties excluded",
            intervention="one seat turns 1..6 for 2..4 turns, fixed or fresh family priorities vs frozen greedy")
    if a.encoder_lr:
        protocol["memory_source"]=sha(Path(__file__).with_name("causal_unroll.py"))
        protocol["frozen"]="rule representation, graph generator and selector; public actor encoder and recurrent memory trainable"
        protocol["memory"]="per seat, current + own preceding observations with initial memory detached"
    if a.noise in ("turn","pivot"):
        protocol["noise_source"]=sha(Path(__file__).with_name("temporal_noise.py"))
    if a.paired and not a.segments:
        protocol.update(control="one focal seat; independent sampled suffixes; frozen dynamic greedy peer; matching initial RNG",
                        objective="terminal +/-1 draw 0; MC+GAE with sibling control variate; skip both if either unknown")
    if a.future:
        protocol["future_source"]=sha(Path(__file__).with_name("public_future.py"))
        protocol["auxiliary"]="public difference after next own decision and next own turn; not a reward"
    save(a.out/"protocol.json",protocol)
    critic=Value(net.cfg.d_model).to(device)
    for p in net.parameters():p.requires_grad_(False)
    actor=list(net.opening_query.parameters())+list(net.action_proj.parameters())
    for p in actor:p.requires_grad_(True)
    opt=torch.optim.AdamW([dict(params=actor,lr=a.lr),dict(params=critic.parameters(),lr=.00035)],weight_decay=.001)
    old_interaction=net.interaction is not None
    if not old_interaction:
        net.cfg.interaction_width=a.width
        net.interaction=PublicInteraction(net.cfg.d_model,a.width).to(device)
    elif net.cfg.interaction_width!=a.width:
        raise ValueError("interaction width mismatch")
    for p in net.interaction.parameters():p.requires_grad_(True)
    group_extra=dict(params=list(net.interaction.parameters()),lr=a.interaction_lr)
    if old_interaction:opt.add_param_group(group_extra)
    if a.resume:
        # A resume receipt and model must belong to exactly one committed round.
        expected=json.loads((a.resume/"manifest.json").read_text())
        if expected["model"]!=sha(a.init) or expected["generation"]!=a.first-1 or expected["critic"]!=sha(a.resume/"critic.pt"):
            raise ValueError("resume mismatch")
        critic.load_state_dict(torch.load(a.resume/"critic.pt",map_location=device,weights_only=True))
        opt.load_state_dict(torch.load(a.init,map_location=device,weights_only=True)["optimizer_state"])
        for group,rate in zip(opt.param_groups,(a.lr,.00035)):group["lr"]=rate
    if not old_interaction:opt.add_param_group(group_extra)
    opt.param_groups[-1]["lr"]=a.interaction_lr
    net.eval()
    encoder_opt=None
    if a.encoder_lr:
        for p in net.state_encoder.parameters():p.requires_grad_(True)
        encoder_opt=torch.optim.AdamW(net.state_encoder.parameters(),lr=a.encoder_lr,weight_decay=.001)
        if a.resume and expected.get("encoder_opt"):
            if sha(a.resume/"encoder_opt.pt")!=expected["encoder_opt"]:raise ValueError("encoder resume hash")
            encoder_opt.load_state_dict(torch.load(a.resume/"encoder_opt.pt",map_location=device,weights_only=True))
            encoder_opt.param_groups[0]["lr"]=a.encoder_lr
    future=None
    if a.future:
        from public_future import PublicFuture
        future=PublicFuture(a.width,device)
        if a.resume and expected.get("future"):
            if sha(a.resume/"future.pt")!=expected["future"]:raise ValueError("future restore hash")
            future.restore(a.resume/"future.pt",device)
        net.interaction.residual[-1].register_forward_pre_hook(future.tap)
    last=a.init;updates=0;totalrows=0
    for it in range(a.rounds):
        g=a.first+it;seed=a.seed+g*707
        if shutil.disk_usage(a.out).free<2_800_000_000:raise OSError("scratch floor")
        if shutil.disk_usage(a.job).free<1_250_000_000:raise OSError("disk floor")
        begin=time.monotonic()
        reportrow={}
        def report(out,rows,done,n,elapsed,phase="collect"):
            u=int((out[:,1]==-1).sum())
            reportrow.update(dict(generation=g,phase=phase,roots=done,requested=n,workers=a.workers,unknown=u,
                games=it*n+done,steps=totalrows+rows,snapshots=it,updates=updates))
            save(a.job/"public.json",reportrow)
            print("SELF",phase,g,done,n,"unknown",u,"rows",rows,"elapsed",round(elapsed,1),flush=True)
        buf=Experience(net,critic,device,a,seed)
        outcomes,timing=game_stream(a.out/f"league_{g:03d}",bank,table,seed,a.games//2 if a.paired else a.games,a.lanes,a.workers,
                                     "paired" if a.paired else "train",buf,report)
        if timing["unknown"]>.05*a.games:raise RuntimeError("unresolved budget")
        report(outcomes,timing["rows"],a.games,a.games,timing["seconds"],"train")
        before=[x.detach().clone() for x in actor]
        prior=net.interaction.residual[-1].weight.detach().clone()
        data=buf.seal(outcomes);del buf
        if a.encoder_lr:enc_before=[p.detach().clone() for p in net.state_encoder.parameters()]
        if a.segments:
            from segment_pairs import learn as learn_segments
            metrics=learn_segments(net,opt,data,a,seed)
        else:
            metrics=learn(net,critic,opt,data,a,seed,future,encoder_opt)
        if a.encoder_lr:
            movement=float(sum((p.detach()-q).square().sum() for p,q in zip(net.state_encoder.parameters(),enc_before)).sqrt())
            history_move=float(sum((p.detach()-q).square().sum() for (key,p),q in zip(net.state_encoder.named_parameters(),enc_before) if key.startswith("history_gru.")).sqrt())
            if not math.isfinite(movement+history_move) or min(movement,history_move)<=0:raise RuntimeError("frozen history")
            metrics.update(encoder_l2=movement,history_l2=history_move)
            del enc_before
        if a.paired:
            metrics["paired"]=data["paired"]
            reportrow.update(ComparedRoots=data["paired"]["forked"],ValidPairsTotal=data["paired"]["known"],
                             paired_roots=data["paired"]["roots"],paired_changed=data["paired"]["outcome_disagree"])
        del data
        movement=float(sum((p.detach()-q).square().sum() for p,q in zip(actor,before)).sqrt())
        interaction_l2=float((net.interaction.residual[-1].weight.detach()-prior).norm())
        if not math.isfinite(interaction_l2) or interaction_l2<=0:raise FloatingPointError("no interaction update")
        metrics["interaction_l2"]=interaction_l2
        if not math.isfinite(movement) or movement==0:raise FloatingPointError("actor did not move")
        updates+=metrics["updates"]; totalrows+=timing["rows"]
        gen=a.out/f"gen_{g:03d}";gen.mkdir()
        cp=gen/f"v8_gen{g:03d}.pt"
        checkpoint_meta=dict(rules_hash=bank.rules_hash,parent_rules_hash=bank.rules_hash,rule_namespace="kernel_v3",
            input_contract="observable-slots-v8.4",protocol=protocol,source=sha(last),generation=g,updates=updates,
            stage="natural-self-play/segments" if a.segments else "natural-self-play/direct",
            metrics=metrics,accounting=timing,train_only=True)
        save_v8_checkpoint(cp,net,opt,checkpoint_meta)
        torch.save(critic.state_dict(),gen/"critic.pt")
        reloaded,cm=load_v8_checkpoint(cp,"cpu");verify_rule_compatibility(bank,None,ckpt_meta=cm)
        if any(not torch.equal(p.detach().cpu(),reloaded.state_dict()[k]) for k,p in net.state_dict().items()):
            raise ValueError("reload mismatch")
        del reloaded
        receipt=dict(model=sha(cp),previous=sha(last),critic=sha(gen/"critic.pt"),generation=g,source_seed=seed,
            elapsed=time.monotonic()-begin,metrics=metrics,actor_l2=movement,peak_vram=torch.cuda.max_memory_allocated(),
            protocol=protocol,train_receipt=sha(a.out/f"league_{g:03d}"/"games.jsonl"),accounting=timing)
        if encoder_opt is not None:
            torch.save(encoder_opt.state_dict(),gen/"encoder_opt.pt")
            receipt["encoder_opt"]=sha(gen/"encoder_opt.pt")
            check=torch.load(gen/"encoder_opt.pt",map_location="cpu",weights_only=True)
            if len(check["state"])!=len(encoder_opt.state) or not check["state"]:raise RuntimeError("encoder optimizer roundtrip")
            del check
        if future is not None:
            future.save(gen/"future.pt")
            receipt["future"]=sha(gen/"future.pt")
            verify=PublicFuture(a.width,"cpu")
            verify.restore(gen/"future.pt","cpu")
            if any(not torch.equal(x.detach().cpu(),verify.state_dict()[k]) for k,x in future.state_dict().items()):
                raise ValueError("future state roundtrip")
        save(gen/"manifest.json",receipt)
        with (a.out/"v8_progress.jsonl").open("a") as log:
            log.write(json.dumps(receipt,allow_nan=False)+"\n")
        last=cp
        print("COMMITTED",g,receipt["model"],metrics,"sec",round(receipt["elapsed"],1),flush=True)
        reportrow.update(snapshots=it+1,phase="done" if it+1==a.rounds else "freeze",loss=metrics["loss"],
                         updates=updates,train_rows=metrics["nonforced"])
        if a.segments:
            reportrow["reference_msd"]=metrics["reference_msd"]
        else:
            reportrow["kl"]=metrics["kl"]
        save(a.job/"public.json",reportrow)
        torch.cuda.empty_cache()


if __name__=="__main__":run()

