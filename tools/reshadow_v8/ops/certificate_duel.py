"""One network-selected public edit, then hand control back to E260."""
import argparse
from pathlib import Path
import torch
from certificate_value import VERSION,Certificate,nominate,read,sha
from neural_duel import Match,run

class DirectCertificate(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        s=torch.load(c.candidate,map_location="cpu",weights_only=True)
        if (s['driver']!=sha(Path(__file__).with_name("certificate_value.py")) or s['version']!=VERSION or
            s['clock']!=sha(Path(__file__).with_name("time_policy.py")) or s['meta']['bank']!=bank.rules_hash or
            s['meta']['actor']!=sha(c.direct) or s['meta']['finish']!=sha(c.finish) or s['meta']['seed']==c.seed):
            raise ValueError("student binding")
        self.student=Certificate(s["width"])
        self.student.load_state_dict(s["state"]);self.student.cuda().eval()
        self.cut=s["cut"]
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,base,_=pack
        past=self.past[uid].clone()
        act=base.clone();conf=torch.zeros(len(uid),device=uid.device)
        test=(self.arm[uid]>0)&(past[:,0]==0)&(y[:,0,0]>=0)
        k=torch.where(test)[0]
        if len(k):
            probs,clock=self.student(ctx[k,:15],x[k],y[k],ep[k],pad[k])
            alt,score=nominate(probs,clock,pad[k],base[k])
            ok=score>=self.cut
            act[k[ok]]=alt[ok];past[k[ok],0]=1.;conf[k]=score
        return base,act,past,torch.full_like(t,2),conf

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--qualifier",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    c=p.parse_args()
    c.public_futures=True;c.expected=VERSION;c.variant="neural-certificates-93"
    c.scope="At most one forecast edit from an anonymous legal menu, no external evaluator or forced suffix."
    c.manifest=dict(auction=sha(__file__),clock=sha(Path(__file__).with_name("time_policy.py")),
        forecast=sha(Path(__file__).with_name("certificate_value.py")))
    if c.mode=="direct":
        if not c.qualifier:raise ValueError("missing qualification")
        r=read(c.qualifier/"protocol.json")
        if r["version"]!=c.variant or any(r[k]!=v for k,v in c.manifest.items()):
            raise ValueError("policy drift")
    run(c,DirectCertificate)
