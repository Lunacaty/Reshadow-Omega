"""Self-execution of the learned object-bound program, not the AST teacher.
The same first action is enacted in both probe arms; one stays with the
program and the other hands straight back to the incumbent. Train split only.
"""
from pathlib import Path
import argparse,torch,time
from .episode_course import ACTOR,WEIGHTS,origin
from .bound_program import G,H,R,conditional
from .stock_probe import finish
from .episode_bank import Episodes
from .bridge_fit import read,write,sha
from .train_v9 import _save_json,load_checkpoint
from .paired_evidence import weights_sha256
from .wave_client import run_v9_wave
from . import resource_guard
BIND="6d50acb930db10235bcabe6c04653b2bcf80a045bd7cea9f436179478fbc9e7c"

class Practice:
    def __init__(self,bank=None):
        self.events={};self.training={};self.retired=set();self.bank=bank

    def store(self,b,y,row,parent,t,before,after,rec):
        if self.bank is None:return
        clip=rec.setdefault('frames',[])
        if len(clip)>=12:return # audit cap only; the game and option continue.
        e=int(b.entity_valid[row].sum());tlen=int(b.event_valid[row].sum());n=int(b.legal_valid[row].sum())
        run=row*b.legal.shape[1];lo=int(b.material_ptr[run]);hi=int(b.material_ptr[run+n])
        q=self.bank
        values=(b.global_vec[row],b.entity[row,:e],b.entity_rule[row,:e],b.event[row,:tlen],
                b.event_subject_rule[row,:tlen],b.event_target_rule[row,:tlen],b.legal[row,:n],
                b.subject[row,:n],b.target[row,:n],b.action_rule[row,:n],b.product_rule[row,:n],
                b.material_ptr[run:run+n+1]-lo,b.material_idx[lo:hi],y['anchor'][row,:n])
        bindings=y['roles'][row,:,rec['kind'],:].argmax(1).cpu().tolist()
        clip.append(dict(index=len(q.index),turn=t,before=before,after=after,bindings=bindings))
        q.observe(parent,t,before,6,after,[v.float().cpu().numpy() if v.is_floating_point()else v.cpu().numpy()for v in values])

    def act(self,parents,b,y):
        q=y["anchor"].masked_fill(~b.legal_valid,-torch.inf)
        n=q.shape[0];i=torch.arange(n,device=q.device)
        role=y["roles"]
        key=y["option"][:,:H,:4].clone()
        related=y["rel"]
        goal_choices=[];relevance=[];masks=[]
        base=q.argmax(-1)
        pay=(related[...,0]>0)|(related[...,2]>0)
        targets=related[...,1]>0
        for k in range(1,G):
            prior=role[:,:,k,:]
            useful=(prior[:,:,1:].amax(-1)>.05+prior[:,:,0])&y["exists"]
            joint=prior*useful[...,None]
            s=conditional(y,torch.full((n,),k,device=q.device,dtype=torch.long),joint,b.legal_valid)
            best=s.argmax(-1)
            # Distinguish prepared/replaced assets from unrelated moves.
            # This includes saving a real instance by not using it now.
            joins=((pay[i,best]|pay[i,base]|targets[i,best])&useful).any(-1)
            ok=joins & (best!=base) & useful.any(-1)&(y["manager"][:,k]>=-.12)
            relevance.append(torch.where(ok,y["manager"][:,k]+.05*useful.sum(1),-1e4))
            goal_choices.append(best);masks.append(useful)
        aims=torch.stack(relevance,1);best=aims.argmax(1)+1
        acts=torch.stack(goal_choices,1)
        bound=torch.stack(masks,1)
        turns=(12*b.global_vec[:,0]).round().to(torch.long)
        raw=base.tolist();current=raw.copy();new_goal=[]
        ids=key.reshape(n,H*4).cpu().numpy()
        costs=y["manager"].tolist();margin=aims.tolist();acts=acts.tolist();valid=bound.tolist()
        clock=turns.tolist()
        for a,p in enumerate(parents):
            t=clock[a];old=raw[a];g=0
            rec=self.events.get(p)
            if p not in self.retired and t>0:
                if rec is None:
                    z=int(best[a])-1;k=z+1
                    if margin[a][z]>-100 and t<=10:
                        g=k;current[a]=acts[a][z]
                        rec=dict(at=t,kind=g,old=old,new=current[a],actions=[[t,old,current[a]]],
                                 end="terminal",seen=1,last=t,assets=sum(valid[a][z]),merit=costs[a][g],
                                 keys=[list(map(float,k))for k,u in zip(ids[a,:H*4].reshape(H,4),valid[a][z],strict=True)if u])
                        self.events[p]=rec
                        # Bounded, preserialized public menu features, not
                        # the winner or any sibling observation.
                        self.training[p]=b.global_vec[a].float().cpu().tolist()+[float(costs[a][g]),float(q[a,old]-q[a,current[a]])]
                else:
                    g=rec["kind"];z=g-1
                    rec["last"]=t;rec["seen"]+=1
                    present=set(tuple(v)for v in ids[a,:H*4].reshape(H,4) if v[0]>0)
                    prior=set(tuple(v)for v in rec["keys"])
                    # On changing recipes, require fresh positive evidence
                    # and an actual new visible binding. If neither exists,
                    # drop the plan even if its score was high earlier.
                    if costs[a][g]<-.17 or not prior&present and (costs[a][g]<=0 or not any(valid[a][z])):
                        rec["end"]="invalid";self.retired.add(p);g=0
                    elif valid[a][z] and any(valid[a][z]) and margin[a][z]>-100:
                        current[a]=acts[a][z]
                        if current[a]!=old:
                            rec["actions"].append([t,old,current[a]])
                            rec["keys"]=[list(map(float,k))for k,u in zip(ids[a,:H*4].reshape(H,4),valid[a][z],strict=True)if u]
            if rec and current[a]!=old:self.store(b,y,a,p,t,old,current[a],rec)
            new_goal.append(g)
        g=torch.tensor(new_goal,device=q.device,dtype=torch.long)
        q=q.scatter(1,torch.tensor(current,device=q.device)[:,None],q.max(1,keepdim=True).values+1)
        y["logits"]=q
        y["option"][:,:H,4:4+R]=role[i,:,g,:]*(g[:,None,None]!=0)
        y["option"][:,H,4+R:]=torch.nn.functional.one_hot(g,G).float()

def main(out,dll):
    pl=read(out/"plan.json")
    if not(out.resolve()==out and sha(dll)==pl["engine"]and pl["intervention"]=="program-probe/1"and
           pl["source"]==WEIGHTS and torch.cuda.is_available()and pl["starts"]==544):
        raise ValueError("unexpected self-execution")
    clk=time.monotonic();dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    baseline=origin(out.parent,dev).eval().requires_grad_(False)
    last=out.parent/"v9_campaign_82_bound/model/v9.pt"
    if sha(last)!=BIND:raise ValueError("unexpected executor checkpoint")
    candidate,_=load_checkpoint(last,dev);candidate.eval().requires_grad_(False)
    parent=baseline.state_dict();values=candidate.state_dict()
    if not candidate.cfg.bound_plan or set(parent)!={k for k in values if not k.startswith("options.")}:
        raise ValueError("illegal program carrier")
    candidate.load_state_dict({**values,**parent},strict=True)
    h=weights_sha256(candidate)
    _save_json(out/"public.json",dict(phase="paired-self-execution",starts=544))
    print("one-sample natural, same backbone, model's typed program",h,flush=True)
    with Episodes(out)as bank:
        p=Practice(bank)
        r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",candidate,dev,opponent_model=baseline,
            mode="natural",split="train",seed=pl["seed"],count=544,lanes=pl["lanes"],
            workers=pl["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,stock_probe=p,
            amp_bf16=False,max_action_budget=12288,k_schedule="1",engine_lock=out/"runtime_v9.json",record_natural_steps=False)
    if sum(len(q.get('frames',()))for q in p.events.values())!=len(bank.index):raise ValueError('lost first or continued menu')
    if r.samples or r.cost["option_policy"]["parents"]!=544:raise ValueError("bad execution study")
    result=finish(out,p,pl,h);result["worker"]=BIND;result["seconds"]=round(time.monotonic()-clk,1)
    result["diagnostic"]=r.cost["option_policy"]
    result["frames"]=len(bank.index)
    result["sha"]={f:sha(out/f)for f in ("plan.json","candidates.json","episodes.v9.gz","wave/models.json","wave/protocol.json",
                 "wave/wave_accounting.json","wave/isolated_arms.json","wave/option_policy.json")}
    write(out/"outcome.json",result)
    _save_json(out/"public.json",dict(phase="done",stats=result["counters"]))
    print(result["counters"],flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);a.add_argument("--dll",type=Path,required=True)
    p=a.parse_args();main(p.out,p.dll)
