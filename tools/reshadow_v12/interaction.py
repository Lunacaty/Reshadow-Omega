"""Learn action interactions from interventions. No game-specific action classes.

One Book per opening. Exact slot prefixes never leave their Book. Only empirical
relations between public action descriptors survive pooling across openings.
"""
from __future__ import annotations

from collections import defaultdict
from collections import deque
from dataclasses import dataclass
from itertools import chain
import random


@dataclass(frozen=True)
class View:
    turn: int
    menu: tuple[str,...]       # semantic, order-independent keys, not replay IDs
    x: tuple[int,...]          # quantized public observation
    base: int
    seal: str                  # audit only, NEVER shared with the policy
    fresh: bool=True

    def unique(self):
        return {k:i for i,k in enumerate(self.menu) if self.menu.count(k)==1}


@dataclass(frozen=True)
class Step:
    v: View
    slot: int

    @property
    def action(self):
        return self.v.menu[self.slot]


@dataclass(frozen=True)
class Run:
    steps: tuple[Step,...]
    result: float

    @property
    def path(self):
        return tuple(s.slot for s in self.steps)


@dataclass(frozen=True)
class Job:
    """Audit and replay a prefix up to the edited menu, then use the frozen actor."""
    script: tuple[Step,...]=()

    def pick(self, i, v):
        if i>=len(self.script):
            return v.base
        wanted=self.script[i]
        if v!=wanted.v:
            raise ValueError("Replay diverged before the intervention")
        return wanted.slot

    def check(self, run):
        if run.steps[:len(self.script)]!=self.script:
            raise ValueError("Incomplete prefix")
        if any(s.slot!=s.v.base for s in run.steps[len(self.script):]):
            raise ValueError("Uncontrolled continuation")


def anchor(run,i,lag):
    """Next own menu on this turn, or first own menu exactly one turn later."""
    t=run.steps[i].v.turn+lag
    for k in range(i+1,len(run.steps)):
        if run.steps[k].v.fresh and run.steps[k].v.turn>=t:
            return k if run.steps[k].v.turn==t else None
    return None


@dataclass(frozen=True, order=True)
class Link:
    cause: str
    lag: int
    response: str
    kind: str                 # availability or interaction


@dataclass(frozen=True)
class Trial:
    link: Link
    hit: bool
    x: tuple[int,...]         # observable BEFORE the first action
    witness: tuple            # book-local audit, not a feature


def delta(run,k):
    # Cached AR submenus can be different while the world hasn't changed.
    for step in run.steps[k+1:]:
        if step.v.turn!=run.steps[k].v.turn:
            return None
        if step.v.fresh:
            return tuple(b-a for a,b in zip(run.steps[k].v.x,step.v.x,strict=True))
    return None


class Book:
    """An expanding tree with a fair queue and a separate interaction-test queue."""

    def __init__(self, seed=0):
        self.rng=random.Random(seed)
        self.runs={}
        self.views={}
        self.done=set()
        self.pending={}
        self.todo=deque()
        self.recent=[]
        self.squares=[]
        self._served=0
        self.baselines={}
        self._scheduled=set()
        self.replications=0

    def add(self,run,job=None):
        if job is not None:
            job.check(run)
        if run.result not in (0,.5,1):
            raise ValueError("Missing terminal outcome")
        path=run.path
        if path in self.runs:
            if run!=self.runs[path]:
                raise ValueError("Same path diverged")
            return
        self.runs[path]=run
        last=max((i for i,s in enumerate(run.steps) if s.slot!=s.v.base),default=-1)
        fresh=[]
        for i,s in enumerate(run.steps):
            v=s.v
            if not (0<=v.base<len(v.menu) and 0<=s.slot<len(v.menu)):
                raise ValueError("Invalid menu")
            p=path[:i]
            if p in self.views and self.views[p]!=v:
                raise ValueError("Repeated public prefix diverged")
            if p not in self.views:
                self.views[p]=v
                for j in range(len(v.menu)):
                    if j!=s.slot:
                        fresh.append(Job(run.steps[:i]+(Step(v,j),)))
            # Require at least one continuation with unmodified base after this edge.
            if i>=last:
                self.baselines[path[:i+1]]=run
                self.done.add(path[:i+1])
            elif path[:i+1] not in self.baselines:
                # Separate a composite rollout into auditable single-edit suffixes.
                fresh.append(Job(run.steps[:i+1]))
        self.rng.shuffle(fresh)
        # Prioritize the requested time window within each insertion, never drop
        # a later menu. FIFO also covers branches outside this window.
        fresh.sort(key=lambda j:j.script[-1].v.turn>6)
        added=[]
        for j in fresh:
            key=tuple(s.slot for s in j.script)
            if key not in self._scheduled:
                self.todo.append(j)
                added.append(j)
                self._scheduled.add(key)
        # Spend some of a small budget on actual descendants instead of first
        # sweeping every alternative of the entire baseline game.
        if last>=0:
            added.sort(key=lambda j:(j.script[-1].v.turn>6,len(j.script)))
            self.recent.extend(reversed(added))

    def _pairs(self):
        for path,a in self.baselines.items():
            i=len(path)-1
            s=a.steps[i]
            if s.slot==s.v.base or s.action not in s.v.unique():
                continue
            z=self.baselines.get(path[:-1]+(s.v.base,))
            if z is None:
                continue
            for lag in (0,1):
                u,v=anchor(a,i,lag),anchor(z,i,lag)
                if u is not None and v is not None:
                    yield i,lag,a,u,z,v

    @staticmethod
    def _matches(a,u,z,v):
        sa,sz=a.steps[u],z.steps[v]
        ma,mz=sa.v.unique(),sz.v.unique()
        if sa.action!=sz.action or sa.action not in ma or sa.action not in mz:
            return
        for b in sorted(ma.keys() & mz.keys() - {sa.action}):
            yield b,Job(a.steps[:u]+(Step(sa.v,ma[b]),)),Job(z.steps[:v]+(Step(sz.v,mz[b]),))

    def jobs(self,n):
        """Keep one FIFO, one recent-descendant and two rectangle slots per cycle."""
        squares=[]
        for _,_,a,u,z,v in self._pairs():
            for _,x,y in self._matches(a,u,z,v):
                squares.extend([x,y])
        self.squares=list(reversed(squares))
        out=[]
        while len(out)<n:
            slot=self._served%4
            preference=(self.todo,self.squares,self.recent,self.squares)[slot]
            j=None
            for queue in (preference,self.recent,self.todo,self.squares):
                while queue:
                    candidate=queue.popleft() if queue is self.todo else queue.pop()
                    key=tuple(s.slot for s in candidate.script)
                    if key not in self.done and key not in self.pending:
                        j=candidate
                        break
                if j is not None:
                    break
            if j is None:
                break
            self.pending[key]=j
            self._served+=1
            out.append(j)
        return out

    def evidence(self):
        """One observation per tested contrast. Never read the terminal score."""
        for i,lag,a,u,z,v in self._pairs():
            s=a.steps[i]
            ma,mz=a.steps[u].v.unique(),z.steps[v].v.unique()
            for b in sorted(set(ma)|set(mz)):
                # A duplicated action is ambiguous, not absent.
                if a.steps[u].v.menu.count(b)>1 or z.steps[v].v.menu.count(b)>1:
                    continue
                if b in mz:
                    continue
                yield Trial(Link(s.action,lag,b,"availability"),True,s.v.x,
                            (a.path[:i+1],z.path[:i+1]))
            for b,ja,jz in self._matches(a,u,z,v):
                pa,pz=(tuple(o.slot for o in j.script) for j in (ja,jz))
                if pa not in self.baselines or pz not in self.baselines:
                    continue
                da,dz,ba,bz=delta(self.baselines[pa],u),delta(self.baselines[pz],v),delta(a,u),delta(z,v)
                if None in (da,dz,ba,bz):
                    continue
                signal=tuple(x-y-r+t for x,y,r,t in zip(da,dz,ba,bz,strict=True))
                yield Trial(Link(s.action,lag,b,"interaction"),any(signal),s.v.x,
                            (pa,pz,a.path[:u+1],z.path[:v+1],signal))

    def misses(self,links):
        """Count failed availability predictions only when both anchors exist."""
        for i,lag,a,u,z,v in self._pairs():
            s=a.steps[i]
            for e in links.get((s.action,lag),()):
                b=e.response
                if (a.steps[u].v.menu.count(b)<=1 and z.steps[v].v.menu.count(b)<=1 and
                    (b not in a.steps[u].v.menu or b in z.steps[v].v.menu)):
                    yield Trial(e,False,s.v.x,(a.path[:i+1],z.path[:i+1]))

    def replication(self,link):
        """Cheapest currently executable missing cell on THIS opening.

        No source prefixes, target observations, scores or slots cross worlds.
        After the first edit, re-check whether a controlled square exists.
        """
        for path,z in self.baselines.items():
            i=len(path)-1
            s=z.steps[i]
            if s.slot!=s.v.base:
                continue
            j=s.v.unique().get(link.cause)
            if j is None or j==s.slot:
                continue
            v=anchor(z,i,link.lag)
            if v is None:
                continue
            nxt=z.steps[v]
            if link.kind=="availability":
                if link.response in nxt.v.menu:
                    continue
            elif link.response not in nxt.v.unique() or link.response==nxt.action:
                continue
            pp=path[:-1]+(j,)
            if pp not in self.baselines:
                if pp not in self.pending:
                    return 3 if link.kind=="interaction" else 1,Job(z.steps[:i]+(Step(s.v,j),))
                continue
            a=self.baselines[pp]
            u=anchor(a,i,link.lag)
            if u is None or link.kind!="interaction":
                continue
            for b,x,y in self._matches(a,u,z,v):
                if b==link.response:
                    missing=[job for job in (x,y) if tuple(o.slot for o in job.script)
                             not in self.pending and tuple(o.slot for o in job.script) not in self.done]
                    if missing:
                        return len(missing),missing[0]
        return None


def allocate(books,replicate=True):
    """One intervention per opening. Recheck singleton links on another deal.

    One in four slots stays reserved for the plain queue. The decision is made
    from the discovery books only and never changes the planned rollout cap.
    """
    assigned={}
    if replicate:
        hits=defaultdict(set)
        for k,book in books.items():
            for t in book.evidence():
                if t.hit:
                    hits[t.link].add(k)
        for e,owners in sorted(hits.items()):
            if len(owners)!=1:
                continue
            best=None
            for k,book in books.items():
                if k in owners or k in assigned or book._served%4==0:
                    continue
                request=book.replication(e)
                if request and (best is None or request[0]<best[0]):
                    best=(request[0],k,request[1])
                    if best[0]==1:
                        break
            if best:
                _,k,job=best
                assigned[k]=job
                books[k].pending[tuple(s.slot for s in job.script)]=job
                books[k]._served+=1
                books[k].replications+=1
    for k,b in books.items():
        if k not in assigned:
            for j in b.jobs(1):
                assigned[k]=j
    return assigned


def distance(x,y):
    if not x:
        return 0.
    return sum(abs(a-b)/(1+abs(a)+abs(b)) for a,b in zip(x,y,strict=True))/len(x)


class Graph:
    """Pool votes by independent opening, not by the number of visits."""
    def __init__(self, data, min_roots=2):
        self.min_roots=min_roots
        self.data=data
        self.edges=defaultdict(list)
        for e,groups in sorted(data.items()):
            if sum(any(ok for _,ok in g) for g in groups)>=min_roots:
                self.edges[e.cause].append(e)

    @classmethod
    def pool(cls,books,min_roots=2):
        records={key:list(book.evidence()) for key,book in books.items()}
        possible=defaultdict(set)
        for t in chain.from_iterable(records.values()):
            if t.link.kind=="availability":
                possible[t.link.cause,t.link.lag].add(t.link)
        data=defaultdict(list)
        for key,book in books.items():
            local=defaultdict(set)
            for t in chain(records[key],book.misses(possible)):
                local[t.link].add((t.x,t.hit))
            for edge,observations in local.items():
                data[edge].append(tuple(sorted(observations)))
        return cls(dict(data),min_roots)

    def weight(self,e,x=None):
        good=total=0.
        for g in self.data[e]:
            votes=[(1. if x is None else 1./(1+8*distance(x,y)),ok) for y,ok in g]
            norm=sum(w for w,_ in votes)
            scale=max(w for w,_ in votes)
            good+=scale*sum(w*ok for w,ok in votes)/norm
            total+=scale
        return max(0.,(2*good-total)/(total+1))

    def dump(self):
        return dict(min_roots=self.min_roots,edges=[
            [e.cause,e.lag,e.response,e.kind,g] for e,g in sorted(self.data.items())])

    @classmethod
    def load(cls,raw):
        return cls({Link(*entry[:4]):entry[4] for entry in raw["edges"]},raw["min_roots"])


class Controller:
    """Select actual legal primitives. No prescribed goal or action bonuses."""
    def __init__(self,graph,depth=5):
        self.g=graph
        self.depth=depth
        self.pending=[]
        self.used=set()
        self.history=[]
        self._cache={}

    def _future(self,a,left):
        if left<=0:
            return 0.
        if (a,left) not in self._cache:
            self._cache[a,left]=max((self.g.weight(e)*(1+.75*self._future(e.response,left-1))
                                     for e in self.g.edges.get(a,())),default=0.)
        return self._cache[a,left]

    def pick(self,v,override=None):
        available=v.unique()
        if override is not None:
            # A single intervention. Future decisions use the same controller,
            # conditioned on what was actually taken instead of the rejected action.
            self.pending=[]
            a=v.menu[override]
            if a in available:
                for edge in self.g.edges.get(a,()):
                    weight=self.g.weight(edge,v.x)
                    if weight>0 and (v.turn+edge.lag,edge) not in self.used:
                        self.pending.append((v.turn+edge.lag,edge,weight))
            self.history.append((a,None))
            return override
        if not v.fresh and self.pending:
            # Evidence was measured after the baseline completed cached AR
            # bindings. Never treat a changed prefix as an unlocked world action.
            self.history.append((None,None))
            return v.base
        candidates=[]
        # A one-turn edge waits for the next own turn. The intermediate policy
        # is the same baseline used to collect this relationship.
        for t,e,w in self.pending:
            if t==v.turn and e.response in available and (v.turn,e) not in self.used:
                candidates.append((w*(1+.75*self._future(e.response,self.depth-1)),e.response,e))
        waits=[entry for entry in self.pending if entry[0]>v.turn]
        self.pending=[]
        link=None
        if candidates:
            _,a,link=max(candidates)
            self.used.add((v.turn,link))
        elif waits:
            self.pending=waits
            self.history.append((None,None))
            return v.base
        else:
            starts=[]
            for a in available:
                for e in self.g.edges.get(a,()):
                    w=self.g.weight(e,v.x)
                    if w>0 and (v.turn+e.lag,e) not in self.used:
                        starts.append((w*(1+.75*self._future(e.response,self.depth-1)),a))
            if not starts:
                self.history.append((None,None))
                return v.base
            _,a=max(starts)
        for edge in self.g.edges.get(a,()):
            weight=self.g.weight(edge,v.x)
            if weight>0 and (v.turn+edge.lag,edge) not in self.used:
                self.pending.append((v.turn+edge.lag,edge,weight))
        self.history.append((a,link))
        return available[a]
