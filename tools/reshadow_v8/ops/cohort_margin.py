"""R122. Jointly estimate changing an entire retention window under
two continuations. Only externally randomized durations supply labels;
estimate the value of a fixed proposal on untouched strata by inverse
assignment probability. Final comparisons are new physical games.
"""
import argparse,json
from pathlib import Path
import torch
from torch import nn
import numpy as np
from wave import sha,save
REV='cohort-margin-122'
def read(p):return json.loads(p.read_bytes())
def rep(h,x):
    # Remove even the pooled hand-slot field. No identity, deal or duration
    # enters the representation; all interventions share the same state.
    return torch.cat((h[:,1:4].float()/10,x[:,:-60],x[:,-59:]),1)
class Net(nn.Module):
    def __init__(self,n):
        super().__init__()
        self.trunk=nn.Sequential(nn.Dropout(.3),nn.Linear(n,32),nn.LayerNorm(32),nn.SiLU(),nn.Dropout(.2))
        self.main=nn.Linear(32,3)
        self.day=nn.Linear(32,9)
        self.later=nn.Linear(32,6)
        self.joint=nn.Linear(32,18)
    def forward(self,x):
        z=self.trunk(x)
        return self.main(z)[:,None,None,:]+.5*self.day(z).view(-1,3,1,3)+.4*self.later(z).view(-1,1,2,3)+.2*self.joint(z).view(-1,3,2,3)
def predict(models,q):
    p=torch.stack([m(q).softmax(-1) for m in models])
    d=p[...,2]-p[...,0]
    return d.mean(0)-.5*d.std(0,unbiased=False)
def diag(effect,day,y):
    # Only the assigned action has a factual paired outcome.
    i=np.arange(len(day))
    pick=effect.argmax(1)
    take=effect[i,pick]>0
    hits=take&(pick==day)
    score=y*hits*3
    net=float(score.sum());se=float(np.linalg.norm(score-score.mean()))
    return dict(n=len(i),accepted=int(take.sum()),observed=int(hits.sum()),
                wins=int((score>0).sum()),costs=int((score<0).sum()),
                durations=np.bincount(pick[take],minlength=3).tolist(),
                ipw=net,low=net-1.96*se,high=net+1.96*se,randomized=float(y.sum()))
def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    path=c.input;s=read(path/'summary.json');p=read(path/'protocol.json');w=path/'cohort.npz'
    if (p['split']!='train' or p['mode']!='collect' or p['version']!='cohort-response-121'
        or s['protocol']!=sha(path/'protocol.json') or s['unknown'] or s['misaligned']
        or p['fork_driver']!=sha(Path(__file__).with_name('cohort_square.py')) or s['forks']['file']!=sha(w)
        or s['receipt']!=sha(path/'arena/games.jsonl') or s['tape']!=sha(path/'factorial.npz')):
        raise ValueError("wrong randomized source")
    with np.load(w,allow_pickle=False)as z:
        keep=z['matched'];h=z['h'][keep];x=z['x'][keep];v=z['score'][keep];days=h[:,-1]-1
        assert (days+1==z['assignment'][h[:,0]]).all()
    assert len(h)==len(set(h[:,0]))==s['matched'] and np.isfinite(x).all()
    diff=v[:,1::2]-v[:,::2]
    for j,name in enumerate(('prepare','prepare_with_future')):assert diff[:,j].sum()==s['effects'][name]['net']
    split=(np.random.default_rng(c.seed+19).permutation(s['starts'])%6)[h[:,0]]
    tr,dv,test=[np.flatnonzero(q)for q in (split<4,split==4,split==5)]
    assert min(len(dv),len(test))>=32
    def gpu(x):return torch.as_tensor(x,device='cuda')
    raw=rep(gpu(h),gpu(x).float())
    center=raw[tr].mean(0);scale=raw[tr].std(0).clamp_min(.007)
    inp=((raw-center)/scale).clamp(-5,5)
    y=gpu(diff).float();label=torch.stack(((-y).relu(),1-y.abs(),y.relu()),-1)
    arm=gpu(days).long();train=gpu(tr);dev=gpu(dv)
    c.out.mkdir();nets=[];weights=[];restart=[];ticks=[]
    def status(stage,step):
        save(c.job/'public.json',dict(generation=64,phase=stage,roots=len(tr),steps=step,requested=c.iters*5))
    for n in range(5):
        torch.manual_seed(c.seed+n*151)
        net=Net(inp.shape[-1]).cuda();opt=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.1)
        best=float('inf');file=c.out/('member%d.pt'%n)
        def ce(i):
            log=net(inp[i])[torch.arange(len(i),device='cuda'),arm[i]].log_softmax(-1)
            return -(log*label[i]).sum(-1).mean()
        for tick in range(1,c.iters+1):
            net.train();idx=train[torch.randint(len(tr),(96,),device='cuda')]
            loss=ce(idx);opt.zero_grad(set_to_none=True);loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True);opt.step()
            if tick%20==0:
                net.eval()
                with torch.no_grad():err=ce(dev).item()
                if err<best:
                    best=err
                    torch.save(dict(state=net.state_dict(),opt=opt.state_dict(),tick=tick,seed=c.seed+n*151,
                          cpu=torch.get_rng_state(),cuda=torch.cuda.get_rng_state()),file)
        m=torch.load(file,weights_only=True,map_location='cpu');q=m.pop('state')
        net.load_state_dict(q);nets.append(net.eval());weights.append(q);restart.append(m);ticks.append(m['tick'])
        status('fit',(n+1)*c.iters)
    with torch.no_grad():e=predict(nets,inp).cpu().numpy()
    def evaluate(k):return [diag(e[k,:,a],days[k],diff[k,a]) for a in (0,1)]
    diagnostic=evaluate(test)
    origin={k:p[k]for k in ('actor','engine','bank','finish','seed','fork_driver','closing','budget','time_policy','initiation')}
    meta=dict(version=REV,generation=64,driver=sha(__file__),origin=origin,tape=sha(w),n=len(h),train=len(tr),
              features=inp.shape[-1],seed=c.seed,steps=c.iters*5,ticks=ticks,fit=evaluate(tr),tune=evaluate(dv),
              diagnostic=diagnostic,trial=False,scope='assigned-window inverse propensity; requires new online pairs')
    policy=c.out/'policy.pt';state=c.out/'restart.pt'
    torch.save(dict(meta=meta,weights=weights,center=center.cpu(),scale=scale.cpu()),policy)
    torch.save(dict(members=restart,sha=sha(policy)),state)
    save(c.out/'summary.json',dict(**meta,sha=sha(policy),restart=sha(state)))
    status('done',c.iters*5);print('CLOSED',diagnostic,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('job','out','input'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--seed',type=int,default=447251237)
    p.add_argument('--iters',type=int,default=320)
    train(p.parse_args())
