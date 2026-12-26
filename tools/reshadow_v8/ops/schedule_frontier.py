"""Public scheduling proposals. Generic alternatives to immediate expenditure.

A portfolio separates having a resource in inventory from consuming it. Probes
trade tempo for inventory at several different horizons. None of the proposal
features participate in the outcome labels.
"""
import torch
from frontier import parser, collect
from tools.reshadow_v8.schema import CHANNEL_TO_IDX


def public_features(g, ent, legal, ep):
    own=(ent[:,:,0]>0) & ~ep
    hand=own & (ent[:,:,1]>0)
    board=(ent[:,:,2]>0) & ~ep
    foe=board & ~own
    # Danger is an exposed board statistic. It only controls sampling.
    damage=(ent[:,:,7]*foe).sum(1,keepdim=True)
    danger=(damage>=g[:,1:2])
    cost=legal[:,:,8].clamp(min=0)*10
    op=legal[:,:,36:68]
    value=op[:,:,1]*10
    def flag(k):
        return op[:,:,11+CHANNEL_TO_IDX[k]]>0
    scale=op[:,:,6]>0
    impact=flag("enemy_leader_damage")|flag("direct_win_match")
    flow=(flag("pp_ramp_or_recover")|flag("cost_reduction")|flag("return_to_hand"))
    extra=(flag("spawn_token_or_copy")|flag("draw_cards"))
    reusable=(flag("fuse_transform")|flag("return_to_hand"))
    # Expense relative to the competing actions in this hand.
    cheap=1/(1+cost)
    saving=(value-cost).clamp(0,10)/10
    access=(hand.float()/(1+ent[:,:,6].clamp(min=0)*10)).sum(1,keepdim=True)
    return cheap,saving,scale,impact,flow,extra,reusable,danger,access


class Scheduling:
    def __init__(self, branches, seed, roots):
        self.b=branches
        self.seed=seed
        self.roots=roots
        self.matrix=None

    def __call__(self,q,g,ent,legal,ep,pad,logits,ctx,fallback):
        device=q.device
        gid=q[:,0:1].long()
        arm=gid%self.b
        if self.matrix is None:
            r=torch.Generator(device=device).manual_seed(self.seed+834331)
            self.matrix=torch.rand(self.roots*self.b,8,generator=r,device=device)
        roll=self.matrix[gid[:,0]]
        # Each prospective deadline refers to own turns only.
        horizon=6+(roll[:,:1]*5).long()
        family=(arm-1)%7
        cheap,saving,scale,impact,flow,extra,reusable,danger,access=public_features(g,ent,legal,ep)
        play=legal[:,:,0]>0
        fuse=legal[:,:,2]>0
        swing=legal[:,:,6]>0
        end=legal[:,:,7]>0
        evolve=(legal[:,:,3]>0)|(legal[:,:,4]>0)
        spendable=legal[:,:,8]<=g[:,3:4]
        ready=(q[:,4:5]>=horizon) | (danger & (roll[:,1:2]<.6))
        latent=((cheap+1.2*saving)>(.48+.48*roll[:,2:3])) | (scale & impact)
        access_goal=latent | (flow & ~extra) | (reusable & ~extra)
        hold=torch.where(family==0, latent,
             torch.where(family==1, latent | (flow & ~extra),
             torch.where(family==2, (impact | latent),
             torch.where(family==3, reusable | (saving>0),
             torch.where(family==4, access_goal,
             torch.where(family==5, flow | (scale & impact),extra & scale))))))
        # Competing programs reserve different amounts of capacity for storage.
        wait=(~ready) & play & hold
        # Prefer using low-commitment actions before scaling effects within a
        # turn. A draw, transform or selection yields a fresh observation.
        liquid=(play & ~impact & ~flow & ~extra)
        prep=play & extra & ~hold
        early=play & scale & ~impact & extra
        late=play & impact & scale
        low=((g[:,8:9]*10)<2+roll[:,3:4]*2)
        # Relative proposal weights, not reward bonuses. Dominated proposals
        # have no path to supervision unless they change the engine outcome.
        strength=(2.+roll[:,4:5]*6.)
        prep_bias=(prep.float() - (early&low).float())*(family!=0).float()
        play_bias=liquid.float()*cheap - (late & low).float()
        weight=logits + torch.where(ready,play_bias,prep_bias)*strength
        weight=weight + (fuse & ((family==3)|(family==6))).float()*(
            (roll[:,5:6]-.5)*14*legal[:,:,9] + (roll[:,6:7]-.5)*10*legal[:,:,14])
        # Alternate exchange versus racing policies. The policy remains free
        # to answer an urgent board even when resources are committed.
        targets=(legal[:,:,13]>0)
        trade=~ready & (family>=4) & swing & targets
        weight=weight + trade.float()*5
        weight=weight.masked_fill(wait,-1e4)
        # End-turn never competes with compulsory prompts.
        return weight.masked_fill(pad,-torch.inf).argmax(-1)


if __name__=="__main__":
    args=parser().parse_args()
    collect(args,Scheduling(args.branches,args.seed,args.roots))
