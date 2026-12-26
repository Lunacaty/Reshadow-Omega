"""R98: a symmetric joint model of the effects of replacing a decision.

Predict solver feasibility, immediate execution and eventual paired
outcomes as different variables. Only the difference in expected game
score may change a decision. There is no reward for a faster finish.
"""
import argparse
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from certificate_value import Certificate, VERSION as PROPOSAL, nominate
from finish_sequence import anonymous
from intervention_data import Trials,read
from wave import save,sha

VERSION="joint-intervention-98"


def layer(inp,d):
    return nn.Sequential(nn.Linear(inp,d),nn.LayerNorm(d),nn.SiLU())


class Potential(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.entities=layer(51,d)
        self.legal=layer(166+6,d)
        self.lookup=nn.Linear(d,d,bias=False)
        self.state=layer(16+4*d,d)
        self.move=nn.Sequential(layer(4*d,d),nn.Dropout(.14),layer(d,d))
        self.feasible=nn.Linear(d,2)
        self.reach=nn.Linear(d,3)
        self.coupling=nn.Sequential(layer(5*d+4,d),nn.Dropout(.20),nn.Linear(d,9))

    def forward(self,g,x,y,ep,pad,b,a,probs,now):
        # A sum allows the model to tell one copy from several. No slot
        # number, entity id or ordering is used as a numeric input.
        e=self.entities(torch.cat((x[:,:,:17],x[:,:,18:]),2))
        m=self.legal(torch.cat((anonymous(y),probs),2))
        def pool(t,mask):
            return t.masked_fill(mask[:,:,None],0).sum(1)/4,t.masked_fill(mask[:,:,None],-1.e4).amax(1)
        s=self.state(torch.cat((g[:,:15],now[:,None],*pool(e,ep),*pool(m,pad)),1))
        attention=(self.lookup(m)@e.transpose(1,2))*e.shape[-1]**-.5
        gathered=attention.masked_fill(ep[:,None,:],-1.e4).softmax(-1)@e
        mm=self.move(torch.cat((m,gathered,s[:,None,:].expand_as(m),m*s[:,None,:]),2))
        proof=self.feasible(mm)
        reach=self.reach(mm)
        i=torch.arange(len(g),device=g.device)
        def side(u,v):
            p,q=mm[i,u],mm[i,v]
            f=torch.cat((s,p,q,p-q,p*q,proof[i,u],proof[i,v]),1)
            return self.coupling(f).reshape(-1,3,3)
        # Swapping the two candidate actions transposes the joint law.
        pair=(side(b,a)+side(a,b).transpose(1,2))*.5
        pair=pair+reach[i,b,:,None]+reach[i,a,None,:]
        return proof,reach,pair


def price(pair):
    law=pair.flatten(1).softmax(1).reshape(-1,3,3)
    gain=law[:,0,1:].sum(1)
    harm=law[:,1:,0].sum(1)
    return gain-harm,gain,harm


def loss_for(learner,proposal,batch):
    (g,x,y,ep,pad,b,a),labels,truth=batch
    with torch.no_grad():
        p,now=proposal(g,x,y,ep,pad)
    evidence,reach,pair=learner(g,x,y,ep,pad,b,a,p,now)
    valid=(labels>=0).float()
    proof=F.cross_entropy(evidence.transpose(1,2),(labels>0).long(),reduction="none")
    proof=((proof*valid).sum(1)/valid.sum(1).clamp_min(1)).mean()
    i=torch.arange(len(a),device=a.device)
    joint=truth[:,0,:,None]*truth[:,1,None,:]
    live=joint.sum((1,2))
    contrast=-(joint.flatten(1)*pair.flatten(1).log_softmax(1)).sum()/live.sum().clamp_min(1)
    marginal=torch.stack((reach[i,b],reach[i,a]),1)
    execute=-(truth*marginal.log_softmax(-1)).sum()/truth.sum().clamp_min(1)
    # Shared consequence model. Unpaired solver rows never enter the
    # paired loss. Both wins and both losses inform its covariance.
    return contrast+.55*execute+proof,torch.stack((contrast,execute,proof)).detach()


@torch.no_grad()
def estimate(ensemble,proposal,d,subset):
    outs=[]
    for at in range(0,len(subset),256):
        (g,x,y,ep,pad,b,a),labels,target=d.get(subset[at:at+256])
        p,now=proposal(g,x,y,ep,pad)
        estimates=torch.stack([torch.stack(price(net(g,x,y,ep,pad,b,a,p,now)[2]),1) for net in ensemble])
        i=torch.arange(len(a),device=g.device)
        outs.append(torch.cat((estimates.mean(0),estimates[:,:,0].std(0,unbiased=False)[:,None],
                   labels[i,b,None],labels[i,a,None]),1).cpu().numpy())
    return np.concatenate(outs)


def report(truth,prediction,cut):
    z=prediction[:,0]-prediction[:,3]>=cut
    delta=truth[z,0,0]-truth[z,1,0]
    before,after=prediction[z,-2:].T
    return dict(cut=float(cut),total=len(z),edits=int(z.sum()),gain=int((delta>0).sum()),
                harm=int((delta<0).sum()),net=float(delta.sum()),
                predicted=float(prediction[z,0].sum()),new_only=int(((before==0)&(after>0)).sum()),
                old_only=int(((before>0)&(after==0)).sum()),
                immediate=truth[z,:,2].sum(0).astype(int).tolist())


def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    c.out.mkdir()
    frozen=torch.load(c.student,map_location="cpu",weights_only=True)
    if (frozen["version"]!=PROPOSAL or frozen["driver"]!=sha(Path(__file__).with_name("certificate_value.py"))
        or frozen["clock"]!=sha(Path(__file__).with_name("time_policy.py"))
        or sha(c.student)!=read(c.student.parent/"summary.json")["sha"]):
        raise ValueError("unbound frozen nomination")
    proposal=Certificate(frozen["width"])
    proposal.load_state_dict(frozen["state"])
    proposal.cuda().requires_grad_(False).eval()
    d=Trials(c,rng)
    if any(any(row[k]!=frozen["meta"][k] for k in ("bank","actor","finish")) for row in d.origins):
        raise ValueError("different baseline")
    ensemble=[];restart=[]
    for member in range(c.members):
        net=Potential(c.width).cuda()
        opt=torch.optim.AdamW(net.parameters(),lr=.0017,weight_decay=.03)
        schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=c.steps,eta_min=.00009)
        # Different subsamples of paired interventions for uncertainty.
        live=rng.choice(d.live,len(d.live),replace=True)
        train=rng.choice(d.train,len(d.train),replace=True)
        total=torch.zeros(3,device="cuda")
        for step in range(1,c.steps+1):
            use=np.concatenate((rng.choice(train,136),rng.choice(live,72)))
            loss,stats=loss_for(net,proposal,d.get(use))
            opt.zero_grad(set_to_none=True);loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),1.5)
            opt.step();schedule.step();total+=stats
            if step%125==0 or step==c.steps:
                print("FIT",member,step,(total/step).cpu().tolist(),flush=True)
                save(c.job/"public.json",dict(phase="fit",roots=len(d.train),member=member,steps=step))
        ensemble.append(net.eval())
        restart.append(dict(optimizer=opt.state_dict(),scheduler=schedule.state_dict(),
                            train=train.tolist(),live=live.tolist()))
    tune,probe=(np.flatnonzero((d.fold==j)&d.diff) for j in (6,7))
    yp=estimate(ensemble,proposal,d,tune)
    # Tune only on the calibration fold. Use a non-negative score margin.
    choices=[report(d.truth[tune],yp,v) for v in (0.,.01,.025,.05,.08,.12,.18,.25)]
    chosen=max(choices,key=lambda r:(r["net"]-np.sqrt(r["gain"]+r["harm"]),-r["cut"]))
    check=estimate(ensemble,proposal,d,probe)
    audit=report(d.truth[probe],check,chosen["cut"])
    np.savez_compressed(c.out/"held.npz",tune=tune,validation=yp,probe=probe,prediction=check)
    trial=all(row["net"]>0 and row["gain"]>=3 for row in (chosen,audit))
    target=c.out/"joint.pt";state=c.out/"restart.pt"
    torch.save(dict(version=VERSION,driver=sha(__file__),inputs=d.origins,proposer=sha(c.student),
                    proposal=frozen,width=c.width,cut=chosen["cut"],
                    states=[net.state_dict() for net in ensemble]),target)
    torch.save(dict(version=VERSION,model=sha(target),restart=restart,seed=c.seed,
               steps=c.steps,rng=rng.bit_generator.state,cuda=torch.cuda.get_rng_state()),state)
    summary=dict(version=VERSION,generation=c.generation,sha=sha(target),restart=sha(state),trial=trial,
        source=sha(__file__),tables=sha(Path(__file__).with_name("intervention_data.py")),origins=d.origins,
        real_train=len(d.live),train=len(d.train),steps=c.steps,members=c.members,grid=choices,
        selected=chosen,held=audit,held_tape=sha(c.out/"held.npz"))
    save(c.out/"summary.json",summary)
    print("JOINT",trial,chosen,audit,flush=True)
    save(c.job/"public.json",dict(phase="done",roots=len(d.train),steps=c.steps*c.members))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","student"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inputs",type=Path,nargs="+",required=True)
    for k in ("seed","generation","steps","width","members"):p.add_argument("--"+k,type=int,required=True)
    train(p.parse_args())
