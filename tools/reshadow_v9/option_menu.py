"""Study, not an actor: single-move, same-root challenges with a rank-two control.

Only the visible student's present action tensors enter the opportunity table.
An axis can support one option without proving the turn or game is won. No
post-move effect, timing, identity, unseen shuffle or outcome enters selection.
"""
from collections import Counter
from types import SimpleNamespace as NS
import hashlib
import numpy as np
import torch
from .menu_ledger import ledger, COLUMNS
from .asset_choice import AssetChoices

FAMILIES=("play","activate","fuse","evolve","super","credit","attack","end","prompt")


def compare(book,legal,ent,subj,tgt,logits):
    """Each axis is a competing use or obligation, never a game reward.

    Spend one offer on a move that gives up something to obtain a different
    opportunity. Near-copies retain separate action identities. A mode or
    target not described by any axis is left unpriced, never 'bad'.
    """
    n=len(logits)
    if (n<2 or len(book)!=n or book.shape[1]!=len(COLUMNS)
            or not np.isfinite(logits).all() or not np.isfinite(book).all()):
        raise ValueError("invalid menu quotes")
    rank=np.argsort(-logits,kind="stable")
    own,base=map(int,rank[:2])
    kind=legal[:,:9].argmax(-1)
    x=dict(zip(COLUMNS,book.T))
    def fetch(ix,d):
        if not len(ent):return np.zeros(n)
        return ent[ix.clip(0,len(ent)-1),d]*((ix>=0)&(ix<len(ent)))
    def positive(k):return (x[k]>0).astype(float)
    def val(k):return x[k].clip(0,1)
    attack=kind==6;move=kind==0
    face=attack&(legal[:,16]>.5)
    combat=attack&~face
    upgrade=(kind==3)|(kind==4)
    aim=(kind==8)&(legal[:,15]>.5)
    spent=x['spend_hand']
    # Damage, trade and product are deliberately separate. Zero actual
    # damage may still be possible (ward, barrier, death trigger, etc.).
    axes={
        'headroom':x['pp_left'].clip(0,1),
        'next_plays':val('play_affordable_after'),
        'immediate_face':face*val('hit_size'),
        'answer_threat':combat*(x['hit_margin']>=-1e-5)*(x['recipient_guard']<=0)*(
            .2+.25*positive('recipient_ward')+.45*val('recipient_size')),
        'board_entry':move*(fetch(subj,17)+fetch(subj,19)).clip(0,1),
        'upgrade':upgrade*(.2+fetch(subj,20)*.2+fetch(subj,46)*.2),
        'activate':(kind==1)*.4,
        'product':positive('known_product')*(.2+.5*(val('product_attack')+val('product_life'))),
        'gain_credit':val('action_credit')*.3,
        'preserve_live_copies':-spent*(1-np.maximum(x['live_substitute'],x['slimmer_substitute'])),
        'preserve_last_known':-spent*x['deck_still_known']*(1-x['deck_possible']),
        'preserve_free':-val('loss_of_free'),
        'preserve_discount':-val('surrendered_discount'),
        'preserve_lanes':-val('other_uses'),
        'keep_attack':-val('trades_face')-val('passes_face'),
        'keep_striker':-val('striker_risk')*val('striker_value'),
        'wait_payment':-val('expires_pp'),
        'wait_priority':-val('expires_actions'),
        'keep_evolution':-positive('uses_evo')-positive('uses_sevo'),
        'target_strength':aim*fetch(tgt,16),
        'target_life':aim*fetch(tgt,18),
        'open_selection':val('choice_remaining'),
        'hand_room':spent,
        'second_source':val('same_product')
    }
    axes={k:np.asarray(v,dtype=np.float32)for k,v in axes.items()}
    table=np.stack(list(axes.values()),axis=1)
    names=list(axes)
    # Bounded geometry: a gain in PP or in the number of cards that fit
    # in that PP should not count five times versus an attack. Use strongest
    # changed reason on each side; the same axis cannot be both reasons.
    scale=np.clip(np.ptp(table,axis=0),.12,1.)
    d=((table-table[own])/scale).clip(-1,1)
    up=d.max(1);down=(-d).max(1)
    ok=(up>.05)&(down>.05)
    ok[own]=False
    if not ok.any():return None
    # Spend exploration when there is a genuine trade. Price *distance*
    # from the policy, not certainty or sign of the outcome.
    gap=(logits[own]-logits).clip(0,20)
    distance=np.sqrt(up.clip(0)*down.clip(0))
    # Mild bias toward distinctive effects over plain next-alternative.
    # Keep abstention (the ordinary second action) as a first-class result.
    intensity=np.linalg.norm(d,axis=1).clip(0,3)
    strength=distance+.20*intensity-.12*np.log1p(gap)
    a=int(np.argmax(np.where(ok,strength,-np.inf)))
    def explanation(i):
        return dict(move=int(i),family=FAMILIES[int(kind[i])],
                    gap=round(float(gap[i]),4),rank=int(np.flatnonzero(rank==i)[0])+1,
                    gains=[names[j] for j in np.argsort(-d[i],kind='stable')[:4] if d[i,j]>.05],
                    costs=[names[j] for j in np.argsort(d[i],kind='stable')[:4] if d[i,j]<-.05],
                    signals={k:round(float(v[i]),4) for k,v in axes.items() if v[i]},
                    substitutes={k:round(float(x[k][i]),4) for k in (
                        'live_substitute','slimmer_substitute','deck_still_known','deck_possible',
                        'deck_unknown','loss_of_free','unknown_replacement','spend_material','same_product',
                        'source_alternatives','target_alternatives') if k in x and x[k][i]})
    return dict(control=explanation(own),proposal=explanation(a),runner=explanation(base),
                n=int(n),qualified=int(ok.sum()),alias=a==base)


class MenuChoice(AssetChoices):
    def __init__(self,seed):
        super().__init__();self.seed=seed;self.coverage=Counter()

    def target_turn(self,pid):
        # Only the intervention clock is scheduled by parent. Neither action
        # scores nor rollout selection use the parent seed, deck or outcome.
        return 2+hashlib.blake2b(('turn:%s:%s'%(self.seed,pid)).encode(),digest_size=1).digest()[0]%7

    def nominate(self,meta,picks,logits,ent,act,subject,target,ptr,mats,g,er,product,rule_count):
        out=meta.copy();alt=np.full(len(meta),-1,dtype="<i4");runner=alt.copy()
        width=act.shape[1]
        for i in np.flatnonzero(meta[:,11]==-5):
            pid,turn,e,n,k=map(int,meta[i,[2,5,6,8,12]])
            if (meta[i,3]!=0 or meta[i,4]!=meta[i,13] or not meta[i,9] or
                not 1<=k<=64 or not 2<=n<=width or meta[i,10]!=-1 or pid in self.events):
                raise ValueError("bad controller")
            out[i,11]=-1
            clock=self.target_turn(pid)
            if turn<clock:continue
            p=ptr[i*width:i*width+n+1]
            t=lambda x:torch.from_numpy(np.array(x,copy=True))[None]
            b=NS(legal=t(act[i,:n]),legal_valid=torch.ones((1,n),dtype=torch.bool),
                 entity=t(ent[i,:e]),entity_valid=torch.ones((1,e),dtype=torch.bool),
                 entity_rule=t(er[i,:e]),global_vec=t(g[i]),product_rule=t(product[i,:n]),
                 subject=t(subject[i,:n]),target=t(target[i,:n]),
                 material_ptr=torch.tensor(p-p[0],dtype=torch.long),
                 material_idx=torch.tensor(mats[p[0]:p[-1]],dtype=torch.long))
            table=ledger(b,rule_count)[0].numpy()
            self.coverage['menus']+=1;self.coverage['actions']+=n
            self.coverage.update(FAMILIES[a]for a in act[i,:n,:9].argmax(-1))
            rec=compare(table,act[i,:n],ent[i,:e],subject[i,:n],target[i,:n],logits[i,:n])
            if not rec or (n<3 and turn<=clock):continue
            if rec["control"]["move"]!=picks[i]:raise ValueError("wrong menu argmax")
            self.events[pid]=dict(rec,k=k,turn=turn,clock=clock)
            out[i,10]=alt[i]=rec["proposal"]["move"]
            runner[i]=rec["runner"]["move"]
        return out,alt,runner

    def close(self,cost):
        cost['menu_coverage']=dict(self.coverage)
        return super().close(cost)

    def project(self,cost,finished):
        controls={}
        core=[]
        for row in finished:
            p,a=row['parent_id'],row['arm_role']
            if a not in (12,13):
                core.append(row);continue
            v=row['score']
            if ((p,a)in controls or p not in self.events or self.events[p]['alias'] or
                (v not in (0.,.5,1.) and not np.isnan(v))):
                raise ValueError("unexpected rank-two result")
            controls[p,a]=v
        want={(p,a)for p,r in self.events.items()if not r['alias']
                 for a in ((12,13)if cost['redraw_source'][p]==2 else (12,))}
        if set(controls)!=want:raise ValueError("missing rank-two control")
        return core
