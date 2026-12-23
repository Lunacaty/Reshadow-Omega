"""Both real actors carry independent public plan state and the same policy.

Corpus records the game actually played, whether it won or lost. Search leaf
scores and unplayed options remain receipts. Only true terminal outcomes
become value labels. This is not yet full counterfactual route supervision.
"""
from collections import defaultdict
from hashlib import sha256
import argparse,gzip,json
from pathlib import Path

import numpy as np
from .episode_bank import Episodes,frames, COLUMNS
from .plan_feedback import RouteOutcome,matched_routes
from .bridge_fit import ROSTER
from .wave_client import run_v9_wave

class _Seat(Episodes):
    slate=True

class SymmetricEpisodes:
    symmetric=True
    def __init__(self,root,full_routes=0,portfolio=False):
        self.root=Path(root)
        self.full_routes=full_routes;self.portfolio=portfolio
        self.games=[self.root/f"seat-{i}" for i in range(2)]
        for d in self.games:d.mkdir()
        self.sinks=tuple(_Seat(d) for d in self.games)
        self.cues=tuple(gzip.open(d/"public-plan.gz","xb",compresslevel=2)for d in self.games)
        for f in self.cues:f.write(b"V9PUBLICPLAN1")
        self.route=None
        if full_routes:
            d=self.root/"routes";d.mkdir()
            self.route=_Seat(d);self.route_keys={}
            self.route_cue=gzip.open(d/"public-plan.gz","xb",compresslevel=2)
            self.route_cue.write(b"V9PUBLICPLAN1")

    def __enter__(self):return self
    def __exit__(self,*exc):
        for s in self.sinks:s.__exit__(*exc)
        for f in self.cues:f.close()
        if self.route is not None:
            self.route.__exit__(*exc);self.route_cue.close()
            with (self.root/"routes"/"observed_index.json").open("x",encoding="utf-8")as f:
                json.dump([[*key,i]for key,i in self.route_keys.items()],f,separators=(",",":"))

    def observe_route(self,meta,turn,raw,arrays,plan):
        group,world,side,seat,step=meta
        key=(group,world,side,step)
        if (self.route is None or key in self.route_keys or seat not in (0,1) or
            not 0<=group<self.full_routes or not 0<=world<(3 if self.portfolio else 2) or
            not 0<=side<(3 if self.portfolio else 2) or step<1):
            raise ValueError("invalid training-only route frame")
        self.route_keys[key]=len(self.route.index)
        self.route.observe(group,turn,raw,7,raw,arrays)
        self.route_cue.write(np.asarray(plan,dtype="<f4",order="C").tobytes())

    def observe_seat(self,parent,seat,turn,raw,role,proposal,arrays,plan):
        if seat not in (0,1) or role not in (-7,7) or plan.shape!=(4,16):
            raise ValueError("unbound real actor")
        self.sinks[seat].observe(parent,turn,raw,role,proposal,arrays)
        self.cues[seat].write(np.asarray(plan,dtype="<f4",order="C").tobytes())

    @staticmethod
    def _read(file):
        with file.open(encoding="utf-8-sig") as fp:return json.load(fp)

    @staticmethod
    def verify_key(frame,seat):
        h=sha256()
        prefix=np.array((seat,frame.turn,len(frame.legal),-1,0),dtype="<i4")
        h.update(np.array([prefix.size],dtype="<i4").tobytes());h.update(prefix.tobytes())
        for k in COLUMNS[:-1]:
            x=np.ascontiguousarray(getattr(frame,k))
            h.update(np.array([x.size],dtype="<i4").tobytes())
            h.update(x.astype(x.dtype.newbyteorder("<"),copy=False).tobytes())
        return h.hexdigest()

    def seal_routes(self,cost,records,weights):
        rr=cost.get("training_routes")
        if rr is None or not 0<len(rr)<=self.full_routes or self.route is None:
            raise ValueError("complete tails were not measured")
        wants=[{} for _ in range(2)]
        for i,x in enumerate(rr):
            if x["index"]!=i or x["seat"] not in (0,1) or x["menu"]<0 or not 1<=x["turn"]<=7:
                raise ValueError("unbound parent")
            parent,seat,menu=x["parent"],x["seat"],x["menu"]
            frame,played=records[parent,seat]["steps"][menu]
            if frame in wants[seat]:raise ValueError("same decision reused")
            wants[seat][frame]=x
        for u in (0,1):
            for f in frames(self.games[u]/"episodes.v9.gz"):
                x=wants[u].pop(f.step,None)
                if x is None:continue
                if (self.verify_key(f,u)!=x["public_root"].lower() or f.parent_id!=x["parent"] or
                    f.b!=x["original"] or not 0<=x["alternative"]<len(f.legal) or
                    any(not 0<=p["first"]<len(f.legal) for p in x.get("alternatives",()))):
                    raise ValueError(("route root different from real observation",x["index"],f.parent_id,u))
                x["root_frame"]=f.step
            if wants[u]:raise ValueError("root tensor absent")
        used=set()
        totals=defaultdict(int)
        for x in rr:
            g=x["index"];root=x["public_root"]
            sides=3 if self.portfolio else 2
            q=np.asarray(x["cues"],dtype=np.float32).reshape(sides,4,16)
            if np.any(q[0]) or not np.isfinite(q).all() or not np.all(q[1:,:,:5].sum(-1)==1):
                raise ValueError("untyped public route")
            if len(x["trials"])!=sides or any(len(y)!=sides for y in x["trials"]) or bool(x.get("portfolio"))!=self.portfolio:
                raise ValueError("complete strategy-by-world matrix required")
            for w,z in enumerate(x["trials"]):
                for side,arm in enumerate(z):
                    if arm["dealing"]!=w or arm["side"]!=side or ((arm["score"]is not None)!=(arm["reason"]=="terminal")):
                        raise ValueError("route tail score is not terminal")
                    arc=[]
                    previous=0
                    for step,t,raw,pick,menu_size in arm.pop("steps"):
                        key=(g,w,side,step)
                        if key not in self.route_keys or key in used or step<=previous:
                            raise ValueError("lost or repeated realized route action")
                        j=self.route_keys[key];r=self.route.index[j]
                        if (r[0]!=g or (r[2],r[3],r[5])!=(t,raw,menu_size) or not 0<=pick<menu_size):
                            raise ValueError("unbound realized route action")
                        arc.append([j,pick]);used.add(key);previous=step
                    arm["execution"]=arc
                    totals["menus"]+=len(arc)
                    totals["terminal_arms"]+=arm["score"]is not None
            identity=weights+"/precaptured-route-rollout/1"
            pair=[RouteOutcome(root,identity,(identity,identity),"train",
                               tuple((str(w),z[side]["score"])for w,z in enumerate(x["trials"][:2])))for side in range(sides)]
            totals["groups"]+=1
            totals["same_first"]+=x["original"]==x["alternative"]
            if self.portfolio:
                ranked=[matched_routes(pair[0],p)for p in pair[1:]]
                x["paired_options"]=ranked
                totals["common_complete"]+=all(y is not None for y in ranked)
                valid=[(y["delta"],-i)for i,y in enumerate(ranked,1)if y and y["direction"]>0]
                vote=-max(valid)[1]if valid and all(y is not None for y in ranked)else None
                totals["first_qualified"]+=bool(ranked[0] and ranked[0]["direction"]>0)
                totals["qualified_in_either"]+=vote is not None
                hold=x["trials"][2]
                # Decision made using only deals 0 and 1. Third deal cannot
                # substitute a winner or break a tie once it has been seen.
                held_delta=None if vote is None or None in (hold[0]["score"],hold[vote]["score"])else hold[vote]["score"]-hold[0]["score"]
                x["contest_choice"]=vote;x["reserved_margin"]=held_delta
                x["rescued_by_second"]=vote==2 and not(ranked[0]and ranked[0]["direction"]>0)
                totals["reserved_checked"]+=held_delta is not None
                totals["reserved_win"]+=held_delta is not None and held_delta>0
                totals["reserved_tie"]+=held_delta==0
                totals["reserved_loss"]+=held_delta is not None and held_delta<0
                totals["rescued_by_second"]+=x["rescued_by_second"]
                totals["rescued_second_confirmed"]+=x["rescued_by_second"]and held_delta is not None and held_delta>=0
            else:
                x["matched"]=matched_routes(*pair)
                totals["common_complete"]+=x["matched"]is not None
                if x["matched"] is not None:totals["directional"]+=bool(x["matched"]["direction"])
        if set(self.route_keys)!=used:raise ValueError("unattached route frame")
        with (self.root/"routes"/"matched.json").open("x",encoding="utf-8")as f:
            json.dump(rr,f,separators=(",",":"))
        return dict(totals,tail_queries=cost["tail_virtual_rows"])

    def seal(self,r,starts):
        w=self.root/"wave"
        p=self._read(w/"protocol.json")
        a=self._read(w/"isolated_arms.json")
        m=self._read(w/"models.json")["weights"]
        if (r.samples or r.cost["fork_fallbacks"] or any(not o.f.closed for o in self.sinks) or
            set(m)!={"anchor","opponent","student"}or len(set(m.values()))!=1 or p["split"]!="train" or
            p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or not p["runtime_symmetric"]or
            not p["runtime_plan_candidate"]or p["runtime_curriculum"] or
            r.cost["emitted_roles"]!=[128]*starts or a["accepted_parent_prefix"]!=starts):
            raise ValueError("source is not symmetric natural self-play")
        def unique(seq,key,want):
            res={}
            for x in seq:
                k=key(x)
                if k in res:raise ValueError("reused physical game or actor")
                res[k]=x
            if set(res)!=want:raise ValueError("missing physical game or actor")
            return res
        ids=set(range(starts));keys={(j,u)for j in ids for u in (0,1)}
        actual=unique(a["rows"],lambda z:z["parent"],ids)
        issued=unique(r.cost["runtime_search"],lambda z:(z["parent"],z["seat"]),keys)
        with gzip.open(w/"public_lines.jsonl.gz","rt",encoding="utf-8")as f:
            tapes=unique(map(json.loads,f),lambda z:(z["parent"],z["seat"]),keys)
        records={}
        active_cues=[0,0]
        for u,bank in enumerate(self.sinks):
            ix=defaultdict(list)
            for j,x in enumerate(bank.index):ix[x[0]].append(j)
            with gzip.open(self.games[u]/"public-plan.gz","rb")as f:
                if f.read(13)!=b"V9PUBLICPLAN1":raise ValueError("wrong plan file")
                for j in range(len(bank.index)):
                    x=f.read(256)
                    if len(x)!=256:raise ValueError("missing predecision plan")
                    active_cues[u]+=bool(np.frombuffer(x,dtype="<f4").any())
                if f.read(1):raise ValueError("surplus plan input")
            for j in sorted(ids):
                t=tapes[j,u]
                rt=issued[j,u]
                o=actual[j]
                sc=o["score"]
                if (t["role"]!=7 or rt["role"]!=7 or o["role"]!=7 or o["matchup"]!="train"
                    or sc not in (0.,.5,1.,None) or not t["rows"] or t["rows"][0]["b"]["move"]!="Mulligan"):
                    raise ValueError("not a natural completed collection source")
                menus=[x["b"] for x in t["rows"]if x["b"]["legal"]>1]
                frame_ids=ix[j]
                if len(menus)!=len(frame_ids)or not menus or not rt["campaign"]["mulligan"]:
                    raise ValueError("not aligned from the actual mulligan")
                executed=[]
                for index,b in zip(frame_ids,menus,strict=True):
                    f=bank.index[index]
                    if (f[0]!=j or f[3]!=b["raw"] or f[5]!=b["legal"] or not 0<=b["pick"]<f[5] or
                        (f[2]!=b["turn"] and b["move"]!="Mulligan") or
                        (f[1]<0 and f[4]!=b["pick"])):
                        raise ValueError(("not the real actor's original legal menu",j,u,index,tuple(f[:6]),b["turn"],b["raw"],b["legal"],b["pick"],b["why"]))
                    executed.append([index,b["pick"]])
                seen=set()
                for q in rt["decisions"]:
                    k=q["menu"]
                    if not 0<=k<len(menus)or k in seen or q["options"][0]!=menus[k]["raw"] or max(q["options"])>=menus[k]["legal"]:
                        raise ValueError("unbound public alternatives")
                    seen.add(k)
                if len(seen)!=rt["calls"]:raise ValueError("missing plan query")
                records[j,u]=dict(parent=j,seat=u,opening=o["opening_sha256"],
                                  score=None if sc is None else sc if u==0 else 1-sc,
                                  steps=executed,search_calls=rt["calls"],
                                  search_changes=rt["changed"],adopted=rt["campaign"]["plan_accepted"])
        physical=sum(actual[j]["score"]is not None for j in ids)
        for j in ids:
            q=[records[j,u]["score"]for u in (0,1)]
            if q!=[None,None] and (None in q or sum(q)!=1.):raise ValueError("counterfeit opposite outcome")
        with (self.root/"episodes.json").open("x",encoding="utf-8")as f:
            json.dump([records[j,u]for j in sorted(ids)for u in (0,1)],f,separators=(",",":"))
        file_names=["episodes.json", "wave/protocol.json","wave/models.json","wave/isolated_arms.json",
                    "wave/route_roster.json", "wave/wave_accounting.json","wave/public_lines.jsonl.gz"]
        file_names.extend(str((d/f).relative_to(self.root))for d in self.games for f in ("episodes.v9.gz","public-plan.gz"))
        route_stats=None
        if self.full_routes:
            schedule=p.get("full_route_train_schedule")
            if schedule is not None:
                by_deck=defaultdict(int)
                for j in schedule:by_deck[j//28]+=1
                if len(schedule)!=starts or len(set(schedule))!=starts or set(by_deck)!={*range(14)} or set(by_deck.values())!={starts//14}:
                    raise ValueError("route sampling is missing natural deck coverage")
            route_stats=self.seal_routes(r.cost,records,next(iter(m.values())))
            file_names.extend("routes/"+f for f in ("episodes.v9.gz","public-plan.gz","matched.json","observed_index.json"))
        sha={}
        for k in file_names:
            with (self.root/k).open("rb")as f:
                h=sha256()
                for z in iter(lambda:f.read(1024*1024),b""):h.update(z)
            sha[k]=h.hexdigest()
        certificate=dict(physical_games=starts,resolved=physical,unresolved=starts-physical,seats=2*starts,
                         real_menus=[len(x.index)for x in self.sinks],active_cues=active_cues,
                         adopted=[sum(records[j,u]["adopted"]for j in ids)for u in (0,1)],
                         search_calls=[sum(records[j,u]["search_calls"]for j in ids)for u in (0,1)],
                         both_seats_same_model=True,controller="one-budgeted-public-planner/1",
                         real_terminal_wdl=True,matched_complete_routes=bool(route_stats and route_stats["common_complete"]),
                         route_stats=route_stats,training_run=False,sha=sha)
        with (self.root/"corpus.json").open("x",encoding="utf-8")as f:json.dump(certificate,f,indent=2)
        return certificate

def collect(dll,root,net,device,*,n,seed,workers,lanes,budget,engineering=False,full_routes=0,portfolio=False):
    root.mkdir(exist_ok=False)
    with SymmetricEpisodes(root,full_routes,portfolio)as sink:
        r,_=run_v9_wave(["dotnet",str(dll)],root/"wave",net,device,mode="natural",split="train",
                  seed=seed,count=n,lanes=lanes,workers=workers,solver_budget=budget,max_turn_span=0,
                  k_schedule="1",opponent_model=net,record_natural_steps=False,
                  runtime_look=True,runtime_probe=engineering,runtime_parallel=True,
                  runtime_goal_candidate=True,runtime_plan_candidate=True,runtime_symmetric=True,
                  runtime_book=sink,runtime_full_routes=full_routes,runtime_portfolio_routes=portfolio,max_action_budget=12288)
    return sink.seal(r,n)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dll",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--frozen-cycle",action="store_true")
    parser.add_argument("--route-tails",type=int,default=0)
    parser.add_argument("--portfolio",action="store_true")
    z=parser.parse_args()
    import torch
    torch.set_num_threads(1)
    if not z.frozen_cycle:
        from .tests.test_v9_runtime_look import ProbeWdl
        with torch.inference_mode():
            n=4
            q=collect(z.dll,z.out,ProbeWdl(),"cpu",n=n,
                     seed=511735962 if z.portfolio else 511721118 if z.route_tails else 511718372,
                     workers=4,lanes=8,budget=38,engineering=True,full_routes=z.route_tails,portfolio=z.portfolio)
        assert q["resolved"]==n and all(q["search_calls"]) and min(q["real_menus"])>4
    else:
        from .bridge_fit import sha
        from .episode_course import origin, WEIGHTS
        from .plan_input import from_frozen_actor
        from .paired_evidence import weights_sha256
        from .train_v9 import _save_json
        from . import resource_guard
        ticket=SymmetricEpisodes._read(z.out/"plan.json")
        if (z.out.resolve()!=z.out or ticket["type"]!="symmetric-corpus/1" or ticket["source"]!=WEIGHTS or
            ticket["engine"]!=sha(z.dll) or not 84<=ticket["starts"]<=280 or
            (z.route_tails and (ticket["starts"]%14 or z.route_tails!=ticket.get("full_routes")))or
            z.portfolio!=bool(ticket.get("portfolio"))or
            not 1<=ticket["workers"]<=8 or not 1<=ticket["lanes"]<=32 or
            not 30<=ticket["budget"]<=128 or not torch.cuda.is_available()):
            raise ValueError("need one fixed full training cycle and the authorized compute envelope")
        d=torch.device("cuda:0");resource_guard.configure(z.out,d)
        torch.manual_seed(187874)
        model=from_frozen_actor(origin(z.out.parent,d)).eval().requires_grad_(False)
        identity=weights_sha256(model)
        _save_json(z.out/"public.json",dict(phase="symmetric self-play",planned_games=ticket["starts"],
                  seats="same frozen starting network on both seats",training_run=False))
        with torch.inference_mode():
            q=collect(z.dll,z.out/"corpus",model,d,n=ticket["starts"],seed=ticket["seed"],
                       workers=ticket["workers"],lanes=ticket["lanes"],budget=ticket["budget"],full_routes=z.route_tails,
                       portfolio=z.portfolio)
        _save_json(z.out/"receipt.json",dict(**q,weights=identity,parent=WEIGHTS,ticket=sha(z.out/"plan.json"),
                    only_offline_collection=True))
        _save_json(z.out/"public.json",dict(phase="symmetric corpus sealed",games=q["physical_games"],
                    resolved=q["resolved"],unresolved=q["unresolved"],real_menus=q["real_menus"],
                    active_cues=q["active_cues"],training_run=False))
    print({k:v for k,v in q.items()if k!="sha"},flush=True)

if __name__=="__main__":main()
