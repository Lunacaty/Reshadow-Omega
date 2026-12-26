"""Training-only paired full-outcome contrasts.

Refer only to each side's observations already paired with a decision. Score
the first action which actually differs, and separately the sequence of
changes that follows. No hidden game log or evaluation file is opened.
"""
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
import json
from wave import sha

class Contrast:
    def __init__(self,path):
        self.path=path
        rd=lambda f:json.loads((path/f).read_text())
        p,s,d=map(rd,("protocol.json","summary.json","arena/design.json"))
        if (p["schema"]!="whole-basket-v1" or p["split"]!="train" or p["seed"]!=d["seed"]
              or d["mode"]!="frontier" or not d["origin"] or not d["basket"] or d["siblings"]!=8
              or d["train_cells"]!=272 or s["complete"]!=p["roots"] or s["unknown"] or s["mismatched"]
              or s["receipt"]!=sha(path/"arena/games.jsonl") or p["programs"]!=sha(path/"programs.json")
              or s["trajectory"]["file"]!=sha(path/"public.npz")):
            raise ValueError("not a sealed fully matched training grid")
        with np.load(path/"public.npz",allow_pickle=False) as data:
            self.raw={k:data[k] for k in data.files}
        self.cfg=p;self.header=h=self.raw["h"].astype(int)
        self.receipt=s["trajectory"]["file"]
        self.n=p["roots"]
        self.x=np.r_[0,h[:,2].cumsum()];self.y=np.r_[0,h[:,3].cumsum()]
        self.seats=rd("programs.json")["seat"]
        rows=sorted(map(json.loads,(path/"arena/games.jsonl").open()),key=lambda r:r["id"])
        if any(row["id"]!=i or row["arm"]!=i%8 or row["i"]!=i//8 or not row["known"] for i,row in enumerate(rows)):
            raise ValueError("unassigned outcomes")
        if any(any(r[k]!=rows[(j//8)*8][k] for k in ("deck0","deck1","shuffle","first"))
                      for j,r in enumerate(rows)):raise ValueError("different roots")
        self.val=np.array([0 if r["winner"]==-2 else 1 if r["winner"]==self.seats[i//8] else -1
                            for i,r in enumerate(rows)],dtype=np.int8)
        if len(self.val)!=8*self.n:raise ValueError("terminal count")
        self.order=np.argsort(h[:,0],kind="stable")
        self.cut=np.r_[0,np.bincount(h[:,0],minlength=len(self.val)).cumsum()]
        self.holdout=(np.random.default_rng(p["seed"]+1193).permutation(self.n)%5)==0
        self.exact=[];self.sequences=[];self.interaction=[]
        self.inspect()

    def track(self,k):
        return self.order[self.cut[k]:self.cut[k+1]]

    def same(self,a,b):
        # Exclude roundoff in the neural context (not a property of the
        # actual game state); require byte-equivalent public observations.
        return (np.array_equal(self.raw["g"][a],self.raw["g"][b]) and
          all(np.array_equal(self.raw[k][ptr[a]:ptr[a+1]],self.raw[k][ptr[b]:ptr[b+1]])
              for k,ptr in (("x",self.x),("y",self.y),("xe",self.x),("ye",self.y),("uses",self.y))))

    def inspect(self):
        h=self.header
        trace=h[:,5]
        meta=defaultdict(Counter)
        seen=set()
        for deal in range(self.n):
            base=deal*8
            scores=self.val[base:base+8]
            for support in (0,4):
                a,b,c,d=scores[support:support+4]
                if d==1 and a==b==c==-1:
                    self.interaction.append(base+support+3)
            for bit in (1,2,4):
                name=("bundle" if bit==1 else "release" if bit==2 else "finish")
                for k in range(8):
                    if k&bit:continue
                    left=base+k;right=left+bit
                    x=self.track(left);y=self.track(right);n=min(len(x),len(y))
                    diff=np.flatnonzero(trace[x[:n]]!=trace[y[:n]])
                    if not len(diff):
                        if self.val[left]!=self.val[right]:meta[name]["unexplained"]+=1
                        continue
                    i=diff[0];a=x[i];b=y[i]
                    if not self.same(a,b):
                        meta[name]["unaligned"]+=1
                        continue
                    meta[name]["different"]+=1
                    if self.val[left]==self.val[right]:continue
                    good=self.val[right]>self.val[left]
                    meta[name]["improved" if good else "worse"]+=1
                    ref=trace[a];other=trace[b]
                    u,v=(y,x) if good else (x,y)
                    win,loss=(other,ref) if good else (ref,other)
                    ident=(deal,h[a,1],self.raw["g"][a].tobytes(),self.raw["x"][self.x[a]:self.x[a+1]].tobytes(),
                          self.raw["y"][self.y[a]:self.y[a+1]].tobytes(),win,loss)
                    if ident in seen:
                        meta[name]["duplicates"]+=1
                        continue
                    seen.add(ident)
                    self.exact.append((deal,bit,a,win,loss,int(good),k))
                    self.sequences.append((u[i:],v[i:]))
            # Label co-use only with actual, visible changes in a single
            # actor's decisions. Exposure without execution isn't a success.
        self.exact=np.asarray(self.exact,dtype=np.int64).reshape(-1,7)
        self.info=dict(count=self.n,source=self.receipt,comparisons=dict(meta),unique=len(self.exact),
           train=int((~self.holdout[self.exact[:,0]]).sum()),joint_only=len(self.interaction))
        if any(v["unexplained"] or v["unaligned"] for v in meta.values()):
            raise ValueError("observed trajectories diverged before intervention: "+str(self.info))

