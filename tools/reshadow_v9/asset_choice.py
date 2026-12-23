"""One free decision about a newly reachable public hand option.

Uses ONLY the student's ordinary visible tensors and its own policy ranking.
No policy input is changed. No card identities, prizes, objective events or
future observations take part. A rival is fixed before either score is seen.
"""
import numpy as np


class AssetChoices:
    def __init__(self):
        self.prices={}
        self.events={}

    def candidate(self,pid,turn,ent,actions,subject,target,ptr,mats,logits,pick,k):
        if pid in self.events:raise ValueError("second resource fork")
        n=len(actions)
        if n<2 or not 0<=pick<n or pick!=int(np.argmax(logits)) or not np.isfinite(logits).all():
            raise ValueError("bad visible policy")
        # A hand entity is linked only by its viewer-local ref and public
        # version, not its engine index or some other lane's card identity.
        own=np.flatnonzero((ent[:,0]==1)&(ent[:,7]>0))
        keys={int(i):(int(round(ent[i,15]*32)),int(round(ent[i,12]*4))) for i in own}
        if len(set(keys.values()))!=len(keys) or any(r<=0 for r,_ in keys.values()):
            raise ValueError("ambiguous actor-visible identity")
        now={key:int(round(ent[i,13]*10))for i,key in keys.items()}
        prior=self.prices.get(pid)
        tags={}
        if prior is not None:
            last,prev,recent=prior
            if turn<last:raise ValueError("backwards owner clock")
            for key,price in now.items():
                if key in recent:tags[key]=recent[key]
                if key in prev and price<prev[key]:tags[key]=("cheaper",turn)
                elif turn==last and key not in prev:tags[key]=("appeared",turn)
        self.prices[pid]=(turn,now,tags)
        if not tags:return -1
        # Compare actual resource use: direct play, consume as a material,
        # or leave THIS entity untouched for this move. An alternate move
        # is not necessarily an entire turn of retention.
        family=np.argmax(actions[:,:9],axis=1)
        if (family==8).any():raise ValueError("a prompt is not a main-phase option")
        if family[pick]not in (0,2,7):return -1
        if len(ptr)!=n+1 or ptr[0] or ptr[-1]!=len(mats) or np.any(np.diff(ptr)<0):
            raise ValueError("unbound materials")
        if len(mats) and (min(mats)<0 or max(mats)>=len(ent)):
            raise ValueError("invisible material")
        owner=np.repeat(np.arange(n),np.diff(ptr))
        best=None
        for i,key in keys.items():
            if key not in tags:continue
            consume=np.zeros(n,bool)
            consume[owner[mats==i]]=True
            played=(family==0)&(subject==i)
            if consume[pick]:
                origin="convert"
                if played.any():other="play";mask=played
                else:other="other";mask=None
            elif played[pick]:
                origin="play"
                if consume.any():other="convert";mask=consume
                else:other="other";mask=None
            elif family[pick]==7 and (played.any() or consume.any()):
                origin="pass";other=None;mask=consume|played
            else:continue
            if mask is None:
                mask=(subject!=i)&(target!=i)&~consume
            if not mask.any():continue
            alt=int(np.argmax(np.where(mask,logits,-np.inf)))
            if alt==pick:raise ValueError("intervention duplicated a move")
            if other is None:other="play" if played[alt]else "convert"
            # Compare two concrete uses first, then the most plausible
            # alternative, breaking ties by the visible menu order.
            order=(int(consume.any()and played.any()),float(logits[alt]),-alt,-i)
            if best is None or order>best[0]:
                source,when=tags[key]
                best=(order,alt,dict(k=k,turn=turn,source=source,age=turn-when,
                                    origin=origin,other=other,dual=bool(consume.any()and played.any()),
                                    gap=float(logits[pick]-logits[alt])))
        if best is None:return -1
        _,alt,self.events[pid]=best
        self.prices.pop(pid,None)
        return alt

    def nominate(self,meta,picks,logits,entity,actions,subject,target,ptr,mats):
        out=meta.copy();alt=np.full(len(meta),-1,dtype="<i4")
        width=actions.shape[1]
        for i in np.flatnonzero(meta[:,11]==-5):
            pid,turn,e,n,k=map(int,meta[i,[2,5,6,8,12]])
            if (meta[i,3]!=0 or meta[i,4]!=meta[i,13] or not meta[i,9] or
                    not 1<=k<=64 or not 2<=n<=width or meta[i,10]!=-1):
                raise ValueError("wrong asset query")
            po=ptr[i*width:i*width+n+1]
            a=self.candidate(pid,turn,entity[i,:e],actions[i,:n],subject[i,:n],target[i,:n],
                             po-po[0],mats[po[0]:po[-1]],logits[i,:n],int(picks[i]),k)
            out[i,10]=alt[i]=a;out[i,11]=-1
        return out,alt

    def close(self,cost):
        rows=cost["ladder_rows"]
        if set(self.events)!={i for i,row in enumerate(rows)if row["at"]}:
            raise ValueError("unmatched enrolled opportunity")
        for i,rec in self.events.items():
            if rows[i]["at"]!=[rec["k"]] or rows[i]["turns"]!=[rec["turn"]]:
                raise ValueError("unmatched asset time")
        # Descriptive facts are never actors' inputs or reward fields.
        return [self.events.get(i)for i in range(len(rows))]
