"""Train on the actual decisions the neural player wants to change.

Commit to a move before any simulated world exists. For each committed
disagreement, measure which of the two actions has a completion under
equal effort, then compare real unassisted continuations. No evaluations.
"""
from pathlib import Path
import numpy as np
import torch
from certificate_value import VERSION, Certificate, nominate, sha
from intent_match import Match
from proof_match import parser, run
from wave import inputs


class Audit(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        checkpoint=torch.load(c.student,map_location="cpu",weights_only=True)
        if (checkpoint["version"]!=VERSION or checkpoint["driver"]!=sha(Path(__file__).with_name("certificate_value.py"))
            or checkpoint["clock"]!=sha(Path(__file__).with_name("time_policy.py"))
            or checkpoint["meta"]["bank"]!=bank.rules_hash or checkpoint["meta"]["seed"]==c.seed
            or checkpoint["meta"]["actor"]!=sha(c.direct) or checkpoint["meta"]["finish"]!=sha(c.finish)):
            raise ValueError("student binding")
        self.student=Certificate(checkpoint["width"])
        self.student.load_state_dict(checkpoint["state"])
        self.student.cuda().eval()
        self.audit_nomination=True
        self.assignment=np.random.default_rng(c.seed+51097).permutation(c.count)%4
        # Half the cohort visits disagreements beyond the old decision
        # boundary. The other half preserves the two earlier confidence bands.
        self.levels=np.array([.015,.015,.065,checkpoint["cut"]],dtype="f")
        self.threshold=torch.tensor(self.levels[self.assignment].repeat(2),device="cuda")
        self.finished=torch.as_tensor(~active,device="cuda")
        self.record=[]
        self.manifest=dict(version="nomination-audit-96",student=sha(c.student),
            proposer=sha(__file__),levels=self.levels.tolist(),
            scope="training: paired real continuations and matched independent solver labels; no solver influence")

    def prioritize(self,h,slab,e,a,k,uid,pad,base,alternative):
        ask=torch.zeros_like(uid,dtype=torch.bool)
        live=torch.where(~self.finished[uid])[0]
        metadata=torch.zeros((len(uid),4),device="cuda")
        if len(live):
            ids=k[live].cpu().numpy()
            g,x,y,ep,mask,_=inputs(h[ids],slab[ids,:16+52*e+172*a],e,a,"cuda")
            probs,now=self.student(g[:,:15],x,y,ep,mask)
            option,edge=nominate(probs,now,mask,base[live])
            accept=(edge>=self.threshold[uid[live]]) & (y[:,0,0]>=0)
            ask[live]=accept
            alternative[live]=option
            order=torch.arange(len(live),device="cuda")
            metadata[live]=torch.stack((now,edge,probs[order,base[live],-1],probs[order,option,-1]),1)
        self.cache=(uid,metadata)
        return alternative,ask.cpu().numpy()

    def considered(self,h,rows,request,response):
        uid,metadata=self.cache
        z=np.flatnonzero(response[rows,1]>0)
        if not len(z):return
        take=rows[z]
        if not np.array_equal(request[take,1],response[take,0]):raise ValueError("nomination changed")
        self.finished[uid[z]]=True
        self.record.append((h[take,0],metadata[z].cpu().numpy()))

    def write_audit(self,root,h,prior,alternate,values):
        gid,metadata=(np.concatenate(col) for col in zip(*self.record))
        if not np.array_equal(gid,h[:,0]):raise ValueError("metadata order")
        path=root/"audit.npz"
        np.savez_compressed(path,gid=gid,proposal=metadata,assignment=self.assignment,thresholds=self.levels)
        groups={}
        for level in np.unique(self.levels):
            eligible=self.levels[self.assignment]==level
            selected=eligible[gid//2]
            groups[str(float(level))]=dict(count=int(eligible.sum()),edits=int(selected.sum()),
                rescued=int(((prior==0)&(alternate>0)&selected).sum()),
                rejected=int(((prior>0)&(alternate==0)&selected).sum()),
                net=float((values[eligible,0]-values[eligible,1]).sum()))
        return dict(sha=sha(path),by_threshold=groups)


if __name__=="__main__":
    p=parser()
    p.add_argument("--student",required=True,type=Path)
    run(p.parse_args(),Audit)
