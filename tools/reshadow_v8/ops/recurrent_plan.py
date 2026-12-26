"""Public controller with isolated imagined histories for two starts and six plans.

Reserve two private scratch rows per game. One is the unchanged visible move,
the other is the alternative sampled BEFORE the hidden-world ballot. All
hypotheses are copied from these pre-response snapshots. The true trajectory
is only ever resumed from the selected snapshot, never from a child's future.
"""
import torch
from public_bundle import ProgramMemory,load,VERSION
from wave import sha,ROSTER

class ForkedProgram(ProgramMemory):
    def __init__(self,c,bank,n,stride):
        p=load(c.program,"cuda")
        if (p["version"]!=VERSION or p["roster"]!=ROSTER or p["rules"]!=bank.rules_hash or
           p["provenance"]["init"]!=sha(c.init) or p["provenance"]["actor"]!=sha(c.apprentice)
           or p["provenance"]["motif"]!=sha(c.harvest) or c.generation!=p["generation"]):
            raise ValueError("unmatched behavior program")
        self.stride=stride
        self.offset=n*stride
        self.staged=torch.zeros(n,device="cuda",dtype=torch.bool)
        super().__init__(p,n*(stride+2),"cuda")

    def resolve(self,games,redirect):
        if not self.staged[games].all():raise ValueError("unstaged continuation")
        self.inherit(games*self.stride,self.offset+2*games+redirect.long())
        self.staged[games]=False

    def rank(self,lanes,t,g,x,y,f,pad,ep,own,leaf,scores):
        eligible=own&(t>0)&~leaf&((~pad).sum(1)>1)
        ix=torch.where(eligible)[0]
        if not len(ix):return scores,None
        key=lanes[ix]
        real=key%self.stride==0
        if self.staged[key[real]//self.stride].any():raise ValueError("uncommitted actor")
        score,cache=self.propose(key,t[ix],g[ix],x[ix],y[ix],f[ix],pad[ix],ep[ix],scores[ix])
        scores[ix]=score.to(scores.dtype)
        return scores,(ix,key,cache)

    def advance(self,record,ask,played,alternative,base,slots,arms):
        if record is None:
            if ask.any():raise ValueError("missing behavior")
            return
        ix,key,cache=record
        fork=ask[ix]
        fixed=torch.where(~fork)[0]
        if len(fixed):
            self.apply(key[fixed],played[ix[fixed]],tuple(x[fixed] for x in cache))
        new=torch.where(fork)[0]
        if len(new)!=int(ask.sum()):raise ValueError("missing fork")
        if not len(new):return
        root=key[new]
        if (root%self.stride).any():raise ValueError("nested ballot")
        game=root//self.stride
        self.staged[game]=True
        staged=self.offset+2*game
        keys=tuple(x[new] for x in cache)
        for k,s in enumerate((base,alternative)):
            self.inherit(staged+k,root)
            self.apply(staged+k,s[ix[new]],keys)
        # Each of the three hypothetical worlds begins with the same
        # appropriate first move. Every later state is read/written by lane.
        self.inherit(root[:,None]+slots[None],staged[:,None]+((slots-1)%arms%2)[None])

