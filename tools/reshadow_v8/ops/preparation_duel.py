"""Export R79 to an actual neural player: no auxiliary worlds.
Propose a decision from current public features; fire at most once.
Two players share the same frozen student and differ only in permission
to accept this proposal. The student's memory uses the played action.
"""
from pathlib import Path
import argparse,torch
from wave import sha
from neural_duel import Match,run
from preparation_probe import propose,proposals,observe
from counterprice import read,Price,REV,score

class Deploy(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        from delay_rank import model
        self.offer=model(c.proposer)
        data=torch.load(c.price,weights_only=True,map_location="cpu")
        self.jury=[]
        for weights in data["states"]:
            member=Price()
            member.load_state_dict(weights)
            self.jury.append(member.cuda().eval())
        self.threshold=data["cut"]
        if not data["trial"] or data["source"]["bank"]!=bank.rules_hash:
            raise ValueError("cannot play this rule set")

    def advance_pair(self,pack,uid,t,locked):
        history=self.past[uid]
        encoded,current,conf,gate,choice=propose(self.offer,self.student,pack,self.cut,history)
        state,menu,origin=encoded
        next_move=current.clone()
        z=torch.where((self.arm[uid]>0)&(self.edits[uid]==0)&~locked&(current==pack[5]))[0]
        if len(z):
            ids=uid[z]
            sub=tuple(v[z] for v in pack)
            # The fourth column is never used by an acting policy. Its
            # agreement bit is removed inside Price, including in training.
            candidates,value=proposals(self.offer,sub,choice[z],torch.zeros(len(z),device=z.device))
            contexts,ratings=observe(sub,tuple(v[z] for v in encoded),history[z],gate[z],choice[z],
                            candidates,value,t[z],self.seen[ids])
            v=score(self.jury,contexts.half().float(),ratings.half().float()[:,:3])
            strongest,member=v.max(1)
            alt=candidates.gather(1,member[:,None]).squeeze(1)
            if not torch.isfinite(strongest).all() or (alt==current[z]).any():raise ValueError("illegal jury")
            picked=strongest>=self.threshold
            next_move[z]=torch.where(picked,alt,current[z])
            conf[z]=strongest.clamp_min(0)
        event=self.student.trace(state,menu,origin,next_move)
        _,now=self.student.memory(event[:,None],history[None].contiguous())
        return current,next_move,now[0],torch.ones_like(uid),conf

def main():
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","proposer","price"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--qualifier",type=Path)
    c=p.parse_args()
    meta=read(c.price.parent/"summary.json")
    policy=torch.load(c.price,map_location="cpu",weights_only=True)
    source=policy["source"]
    if (not meta["trial"] or not policy["trial"] or policy["version"]!=REV or meta["sha"]!=sha(c.price)
        or source["offer"]!=sha(c.proposer) or source["student"]!=sha(c.candidate)
        or source["probe"]!=sha(Path(__file__).with_name("preparation_probe.py"))
        or source["bridge"]!=sha(Path(__file__).with_name("neural_program.py"))
        or policy["code"]!=sha(Path(__file__).with_name("counterprice.py"))
        or source["actor"]!=sha(c.direct) or source["finish"]!=sha(c.finish)):
        raise ValueError("teacher or inference inputs changed")
    c.scope="first public opportunity with a positive calibrated alternative; no lookahead"
    c.variant="recurrent-price-duel-79"
    c.manifest=dict(proposer=sha(c.proposer),price=sha(c.price),scene=sha(__file__))
    if c.mode=="direct":
        pre=read(c.qualifier/"protocol.json")
        if any(pre[k]!=v for k,v in c.manifest.items()) or pre["version"]!=c.variant:
            raise ValueError("different release than training trial")
    run(c,Deploy)

if __name__=="__main__":main()
