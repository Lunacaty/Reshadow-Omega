"""Batched V8 engine transport. SHA-verified rule features, per-seat memory and blind/eval isolation."""
from __future__ import annotations
from pathlib import Path
from contextlib import contextmanager
import hashlib, json, struct, subprocess, sys, time, os, re
import numpy as np
import torch

from tools.reshadow_v8.schema import (V8RuleBank, _semantics, encode_actor_state, encode_legal_actions,
                                      assert_no_hidden_leakage, verify_rule_compatibility)
from tools.reshadow_v8.train_v8 import load_v8_checkpoint

ROSTER="F3A7B2DA242E05ECB2BD06F3D64E5F1E75C4BA0AEE9CCBD094D7642EB4CA9A22"

def sha(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def save(p,value):
    t=p.with_suffix(".partial")
    t.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    t.replace(p)


def semantics(path,bank):
    ids=sorted({int(x.split(":")[1]) for x in bank.op_ids if re.match(r"^card:\d+:",x)})
    if not ids:raise ValueError("missing semantics")
    with open(path,"xb") as fd:
        fd.write(struct.pack("<ii",0x3853454d,len(ids)))
        for x in ids:
            fd.write(struct.pack("<i",x))
            for verb in ("play","fuse","engage"):
                fd.write(struct.pack("<32f",*_semantics(bank,x,verb)))


def packet(fd,n):
    data=bytearray(n)
    view=memoryview(data)
    while view:
        got=fd.readinto(view)
        if got is None or got<=0:raise EOFError(f"engine incomplete ({n-len(view)}/{n})")
        view=view[got:]
    return data


def game_stream(out,bank,table,seed,count,lanes,workers,mode,policy,report=None,start=0,branches=0,guide=None,details=False,revisit=None,transactions=False,same_source=False,compact=False,reserve=False,basket=False,yoked=False,origin=False,repeat_transactions=False,opening_chance=False,turn_critic=False,critic_train=False,turn_options=False,turn_settle=False,turn_develop=False,turn_program=False,turn_demand=False,turn_exchange=False,turn_renew=False,turn_portfolio=False,turn_evidence=False,turn_credit=False,turn_common_prior=False,turn_list_posterior=False,turn_list_paired=False):
    if mode not in ("probe","train","eval","paired","research","frontier","prospective","online"):raise ValueError("stream mode")
    if mode in ("frontier","prospective") and not 2<=branches<=64:raise ValueError("branch count")
    siblings=branches if mode in ("frontier","prospective") else 2 if mode in ("eval","paired","research","online") else 1
    n=count*siblings
    begin=start*siblings
    args=["dotnet","bin/DeckSearch.dll","--v8-wave","--seed",str(seed),"--start",str(start),"--count",str(count),
          "--workers",str(workers),"--lanes",str(lanes),"--out",str(out),"--mode",mode,
          "--rules",bank.rules_hash,"--roster",ROSTER,"--table",str(table),"--roster-dir","roster"]
    if mode in ("frontier","prospective"):args+=["--branches",str(branches)]
    if guide is not None:
        if mode not in ("frontier","eval","prospective","online") or start!=0:raise ValueError("guide schedule")
        if mode in ("eval","online") and not details:raise ValueError("evaluation guide requires projected menus")
        args+=["--guide",str(guide)]
    if turn_list_paired and not turn_list_posterior:raise ValueError("list comparison requires posterior")
    if turn_list_posterior:
        if not turn_common_prior or not turn_portfolio:raise ValueError("paired portfolio required")
        args+=["--turn-list-posterior"]
        if turn_list_paired:args+=["--turn-list-paired"]
    if turn_common_prior:
        if not (yoked and turn_program):raise ValueError("common priors require paired programs")
        args+=["--turn-common-prior"]
    siblings_after=getattr(policy,"sibling_proof",False)
    navigator=getattr(policy,"terminal_prior",None)
    time_policy=getattr(policy,"time_policy",None)
    adaptive=bool(getattr(policy,"adaptive_terminal",False))
    outcome_options=bool(getattr(policy,"outcome_options",False))
    paired_menu=bool(getattr(policy,"paired_menu",False))
    if paired_menu:
        if not outcome_options:raise ValueError("comparison menu requires nomination")
        args+=["--paired-menu"]
    revisable=bool(getattr(policy,"revisable_exchange",False))
    if revisable != (adaptive and outcome_options and paired_menu):
        raise ValueError("need explicitly matched close policies")
    if revisable:args+=["--revisable-exchange"]
    future=bool(getattr(policy,"future_exchange",False))
    if future:
        if not revisable:raise ValueError("future option must be withdrawable")
        args+=["--future-exchange"]
    contested=bool(getattr(policy,"contested_window",False))
    if contested:
        if not revisable or future:raise ValueError("bad contested protocol")
        args+=["--contested-window"]
    map_file=getattr(policy,"query_map",None)
    teaching=bool(getattr(policy,"neural_transfer",False))
    if teaching:
        if not critic_train or not revisable or map_file is not None or contested or future:
            raise ValueError("transfer requires a lone active training planner")
        args+=["--neural-transfer"]
    route=bool(getattr(policy,"linked_route",False))
    fallback=bool(getattr(policy,"fallback_bridge",False))
    cues=bool(getattr(policy,"cue_pilot",False))
    if cues and not fallback:raise ValueError("requires R105")
    reply_race=bool(getattr(policy,"reply_race",False))
    if reply_race and not fallback:raise ValueError("reply race requires fallback")
    if fallback:
        if not revisable or route or teaching or future or contested or map_file is not None:
            raise ValueError("incompatible late-planning controller")
        args+=["--fallback-bridge"]
        if cues:args+=["--cue-pilot"]
        if reply_race:args+=["--reply-race"]
    use_program=bool(getattr(policy,"use_program",False))
    if use_program:
        if not revisable or route or teaching or future or contested or map_file is not None:
            raise ValueError("incompatible use program")
        args+=["--use-program"]
    reactive=bool(getattr(policy,"reactive_window",False))
    proof=bool(getattr(policy,"choice_proof",False))
    if proof:
        if not revisable or not critic_train or route or reactive or contested or future or teaching or map_file is not None:
            raise ValueError("forced choices belong only to a training cohort")
        args+=["--choice-proof"]
    forward_bridge=bool(getattr(policy,"forward_bridge",False))
    if forward_bridge:
        if not proof:raise ValueError("missing bridge proof collector")
        args+=["--forward-bridge"]
    patient_bridge=bool(getattr(policy,"patient_bridge",False))
    if patient_bridge:
        if not forward_bridge:raise ValueError("requires the shared forward protocol")
        args+=["--patient-bridge"]
    covering=bool(getattr(policy,"common_outcomes",False))
    if covering:
        if not patient_bridge:raise ValueError("coverage requires the paired controller")
        args+=["--common-outcomes"]
    audit_nomination=bool(getattr(policy,"audit_nomination",False))
    if audit_nomination:
        if not proof or forward_bridge:raise ValueError("nomination and bridge are separate experiments")
        args+=["--audit-nomination"]
    if reactive:
        if not revisable or route or contested or future or teaching or map_file is not None or getattr(policy,"extended_confirmation",False):
            raise ValueError("incompatible adaptive controller")
        args+=["--reactive-window"]
    switch=bool(getattr(policy,"paired_switchback",False))
    square=bool(getattr(policy,"future_square",False))
    cohorts=bool(getattr(policy,"public_cohorts",False))
    if cohorts and not square:raise ValueError("illegal cohort probe")
    if square:
        if not (adaptive and mode=="online" and critic_train and not revisable and not outcome_options
                and not turn_options and not switch and count%2==0):
            raise ValueError("training-only initiative factorial")
        args+=["--future-square"]
        if cohorts:args+=["--public-cohorts"]
    if switch:
        if route or not revisable or contested or future or teaching or map_file is not None:
            raise ValueError("conflicting crossing policies")
        args+=["--paired-switchback"]
    if route:
        if teaching or map_file is not None or contested or future or not revisable or getattr(policy,"extended_confirmation",False):
            raise ValueError("same-route collision")
        args+=["--linked-route"]
    appeal=bool(getattr(policy,"extended_confirmation",False))
    if appeal:
        if map_file is not None or contested or future or not revisable:raise ValueError("overlay collision")
        args+=["--extended-confirmation"]
    if map_file is not None:
        if contested or future or not revisable:raise ValueError("incompatible joint map")
        args+=["--query-map",str(map_file)]
    panel=bool(getattr(policy,"transaction_panel",False))
    settlement_panel=bool(getattr(policy,"settlement_panel",False))
    if settlement_panel:
        if not panel:raise ValueError("missing settlement panel")
        args+=["--settlement-panel"]
    if panel:
        if not (revisable and critic_train and count%2==0):raise ValueError("training panel only")
        args+=["--transaction-panel"]
    if outcome_options:
        if time_policy is None or (adaptive and not revisable) or turn_options:raise ValueError("invalid action exchange")
        args+=["--outcome-options"]
    if adaptive:
        if time_policy is None:raise ValueError("missing public continuation policy")
        args+=["--adaptive-terminal"]
    if time_policy is not None:
        if (navigator is None or (getattr(policy,"terminal_scope",None)!="relay" and not
                (adaptive and getattr(policy,"terminal_scope",None)=="live")) or
                getattr(policy,"test_reserve",False) or siblings_after):
            raise ValueError("time policy requires a paired relay")
        args+=["--time-policy",str(time_policy)]
    if siblings_after:
        if (navigator is None or mode!="online" or not critic_train or turn_options or
                getattr(policy,"terminal_scope","direct")!="direct"):raise ValueError("direct training only")
        args+=["--sibling-proof"]
    if navigator is not None:
        limit=int(policy.terminal_budget)
        scope=getattr(policy,"terminal_scope","direct")
        portfolio=scope in ("live","foresee","together")
        if (mode!="online" or not turn_critic or not yoked or not 1<=limit<=40 or
            (turn_options and not portfolio) or (portfolio and not (turn_common_prior and turn_portfolio))):
            raise ValueError("terminal pilot requires a paired comparison")
        args+=["--terminal-prior",str(navigator),"--terminal-budget",str(limit),"--terminal-scope",scope]
        if scope in ("transit","relay"):args+=["--transit-prior",str(policy.transit_prior)]
        if getattr(policy,"test_reserve",False):
            if scope!="relay":raise ValueError("reserve domain")
            args+=["--release-option"]
    reconsider=getattr(policy,"reconsider",False)
    if reconsider:
        if not turn_common_prior or not turn_renew or not turn_portfolio or critic_train:
            raise ValueError("follow-up requires paired evaluation")
        args+=["--turn-reconsider"]
    if turn_credit:
        if not (turn_evidence and turn_settle and critic_train):raise ValueError("learning-only horizons")
        args+=["--turn-credit"]
    if turn_evidence:
        if not critic_train or not turn_program:raise ValueError('exposure on evaluation')
        args+=['--turn-evidence']
    if turn_portfolio:
        if not turn_exchange:raise ValueError('missing physical continuation')
        args+=['--turn-portfolio']
    if turn_renew:
        if not turn_program:raise ValueError('renewable program budget')
        args+=['--turn-renew']
    if turn_exchange:
        if turn_demand or not turn_program:raise ValueError('incompatible exchange')
        args+=['--turn-exchange']
    if turn_demand:
        if not turn_program:raise ValueError('future demand requires programs')
        args+=['--turn-demand']
    if turn_program:
        if not turn_develop:raise ValueError("programs require development")
        args+=["--turn-program"]
    if turn_develop:
        if not turn_settle:raise ValueError("unbound forecast requires settlement")
        args+=["--turn-develop"]
    if turn_settle:
        if not turn_options:raise ValueError("settlement requires multi-turn options")
        args+=["--turn-settle"]
    if turn_options:
        if not turn_critic:raise ValueError("multi-round support requires temporal critic")
        args+=["--turn-options"]
    terminal_ballot=bool(getattr(policy,"terminal_ballot",False))
    if terminal_ballot:
        blind_jury=bool(getattr(policy,"blind_jury",False))
        if blind_jury==critic_train or navigator is not None or turn_options or revisit or not turn_critic:raise ValueError("jury split mismatch")
        args+=["--terminal-jury-eval" if blind_jury else "--terminal-ballot"]
        if getattr(policy,"conditional_jury",False):args+=["--conditional-jury"]
    if critic_train and not turn_critic:raise ValueError("temporal training disabled")
    if turn_critic:
        if mode!="online" or not (opening_chance and yoked and reserve):raise ValueError("temporal actor incompatibility")
        args+=["--turn-critic"]
        if critic_train:args+=["--turn-critic-train"]
    if opening_chance:
        if not details or not guide or (mode not in ("frontier","eval") and not turn_critic) or revisit is not None:
            raise ValueError("natural opening chance only")
        args+=["--opening-chance"]
    if origin:
        if not basket:raise ValueError("hand origin requires basket")
        args+=["--origin"]
    if yoked:
        if not turn_critic and (mode!="eval" or not (basket or transactions)):raise ValueError("yoked policy comparison")
        args+=["--yoked"]
    if basket:
        if not reserve or mode=="online":raise ValueError("disjoint basket scope")
        args+=["--basket"]
    if reserve:
        if transactions or revisit is not None or not details or not guide or mode not in ("frontier","eval","online"):
            raise ValueError("object reservation scope")
        args+=["--reserve"]
    if compact:
        if mode not in ("eval","online"):raise ValueError("compact scope")
        args+=["--compact"]
    if same_source:
        if not (transactions or revisit is not None):raise ValueError("missing public identity labels")
        args+=["--same-source"]
    if transactions:
        if not details or revisit is not None or mode not in ("eval","frontier"):raise ValueError("live transactions")
        args+=["--transactions"]
    if repeat_transactions:
        if not (transactions and same_source):raise ValueError("transaction lineage required")
        args+=["--transactions-many"]
    if revisit is not None:
        if mode!="frontier" or not details or start:raise ValueError("training revisit only")
        args+=["--revisit",str(revisit)]
    if details:
        if guide is None:raise ValueError("missing guide")
        args+=["--details"]
    elapsed=time.monotonic()
    env=dict(os.environ,DOTNET_PROCESSOR_COUNT=str(workers))
    with open(out.with_suffix(".stderr"),"xb") as err,subprocess.Popen(args,stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=err,env=env,bufsize=0) as proc:
        outcomes=np.full((n,5),-999,np.int32)
        step=rows=done=0; longest=0; next_pulse=elapsed
        try:
            if packet(proc.stdout,8)!=(b"V8WAVE25" if outcome_options else b"V8WAVE24" if turn_list_posterior else b"V8WAVE23" if turn_common_prior else b"V8WAVE22" if turn_credit else b"V8WAVE21" if turn_portfolio else b"V8WAVE20" if turn_renew else b"V8WAVE19" if turn_exchange else b"V8WAVE18" if turn_demand else b"V8WAVE17" if turn_program else b"V8WAVE16" if turn_develop else b"V8WAVE15" if turn_settle else b"V8WAVE14" if turn_options else b"V8WAVE13" if turn_critic else b"V8WAVE12" if opening_chance else b"V8WAVE11" if origin else b"V8WAVE10" if basket else b"V8WAVE09" if mode=="online" and reserve else b"V8WAVE08" if reserve else b"V8WAVE07" if transactions else b"V8WAVE06" if revisit is not None else b"V8WAVE05" if mode=="online" else b"V8WAVE04" if mode=="prospective" else b"V8WAVE03" if details else b"V8WAVE02" if guide is not None else b"V8WAVE01"):raise ValueError("wave version")
            while True:
                b,nf,e,a,total=struct.unpack("<5i",packet(proc.stdout,20))
                if not(0<=b<=lanes and 0<=nf<=lanes and 1<=e<=512 and 0<=a<=4096 and done+nf==total<=n):
                    raise ValueError("bad wave header")
                if nf:
                    end=np.frombuffer(packet(proc.stdout,nf*20),dtype="<i4").reshape(nf,5)
                    idx=end[:,0]-begin
                    if idx.min()<0 or idx.max()>=n or len(set(idx))!=nf or (outcomes[idx,0]!=-999).any():
                        raise ValueError("repeated terminal")
                    outcomes[idx]=end
                    done=total
                now=time.monotonic()
                if report and (now>=next_pulse or done==n):
                    report(outcomes,rows,done,n,now-elapsed)
                    next_pulse=now+5.0
                if not b:
                    if done==n:break
                    if not nf:raise RuntimeError("no progress")
                    step+=1
                    continue
                width=(96 if opening_chance else 0)+16+e*52+a*172+(2*a if reserve or transactions or revisit is not None else 0)+(24*(e+a) if details else 0)
                if b*width>32_000_000:raise ValueError("wave cap")
                cols=10 if mode=="online" else 5 if guide is None else 8
                head=np.frombuffer(packet(proc.stdout,b*cols*4),dtype="<i4").reshape(b,cols)
                if guide is not None and ((head[:,5]<-1)|(head[:,5]>=head[:,3])).any():
                    raise ValueError("invalid plan advice")
                if ((head[:,0]<begin)|(head[:,0]>=begin+n)|(head[:,1]<0)|(head[:,1]>1)|
                    (head[:,2]<1)|(head[:,2]>e)|(head[:,3]<1)|(head[:,3]>a)).any():raise ValueError("wave menu")
                if (outcomes[head[:,0]-begin,0]!=-999).any():raise ValueError("late action")
                slab=torch.frombuffer(packet(proc.stdout,b*width*4),dtype=torch.float32).view(b,width)
                if outcome_options:
                    exchanged=False
                    if covering:policy.extra_options=None
                    def compare(nominations):
                        nonlocal exchanged
                        if exchanged:raise ValueError("duplicate nomination")
                        exchanged=True
                        request=np.asarray(nominations,dtype="<i4")
                        asking=request[:,0]>=0
                        if (request.shape!=(b,2) or np.any(request[~asking]!=-1)
                            or np.any(request[asking]<0) or np.any(request>=head[:,3:4])
                            or np.any(asking & ((head[:,5]>=0)|(head[:,8]!=0)|(head[:,4]<1)|
                                                (request[:,0]==request[:,1])))):
                            raise ValueError("invalid pilot options")
                        proc.stdin.write(request.tobytes())
                        if covering:
                            more=policy.extra_options
                            if more is None:more=np.full_like(request,-1)
                            if (more.shape!=request.shape or np.any(more[~asking]!=-1)
                                or np.any(more< -1) or np.any(more>=head[:,3:4])):
                                raise ValueError("invalid complementary options")
                            proc.stdin.write(more.astype("<i4",copy=False).tobytes())
                        response=np.frombuffer(packet(proc.stdout,8*b),dtype="<i4").reshape(b,2)
                        if (np.any(response[:,0]<-1) or np.any(response[:,0]>=head[:,3]) or
                            np.any(response[:,1]<0) or np.any(response[~asking,0]!=-1) or
                            np.any(response[~asking,1]!=0) or np.any(response[asking,0]==request[asking,0])):
                            raise ValueError("invalid intervention")
                        return response
                    policy.compare=compare
                # Never pass terminal vectors, future seeds, deck labels or opponent inputs to the policy.
                choice=np.asarray(policy(step,head,slab,e,a),dtype="<i4")
                if outcome_options:
                    if not exchanged:compare(np.full((b,2),-1,dtype="<i4"))
                    del policy.compare
                if basket:
                    if (choice.shape!=(b,2) or (choice[:,0]<0).any() or (choice[:,1]<-1).any()
                       or (choice[:,0]>=head[:,3]).any() or (choice[:,1]>=2**23).any()):
                        raise ValueError("invalid hand basket")
                elif reserve and mode!="online":
                    if (choice.shape!=(b,2) or (choice[:,0]<0).any() or (choice[:,1]<-1).any()
                            or (choice>=head[:,3:4]).any()):raise ValueError("invalid reservation packet")
                elif siblings_after:
                    if (choice.shape!=(b,2) or (choice[:,0]<0).any() or (choice[:,1]<-1).any()
                       or (choice>=head[:,3:4]).any() or (choice[:,0]==choice[:,1]).any()
                       or ((choice[:,1]>=0)&((head[:,7]!=1)|(head[:,8]!=0)|(head[:,5]!=choice[:,0]))).any()):
                        raise ValueError("counterpart not an eligible alternative")
                elif square:
                    if (choice.shape!=(b,2) or (choice[:,0]<0).any() or (choice[:,0]>=head[:,3]).any()
                        or (choice[:,1]<-1).any() or (choice[:,1]>(1023 if cohorts else 0)).any()
                        or ((choice[:,1]>0)&((choice[:,1]&(choice[:,1]-1))!=0)).any()
                        or ((choice[:,1]>=0)&((head[:,8]!=0)|(head[:,4]<1)|(head[:,3]<2)|(head[:,5]>=0))).any()):
                        raise ValueError("unexpected independent rollout marker")
                elif turn_critic:
                    priced=(head[:,6]==2)&(head[:,8]>0)
                    if turn_settle:
                        if choice.shape!=(b,2) or (choice[:,0]<0).any() or (choice[:,0]>=head[:,3]).any():raise ValueError("branch play")
                        mat=slab[:,16+e*52:16+e*52+a*172].view(b,a,172).numpy()
                        priced=(head[:,6]==3)&(head[:,8]>0)&(mat[np.arange(b),choice[:,0],7]>0)
                    if choice.shape!=(b,2):raise ValueError("response width")
                    proposal=choice[:,1]
                    commit=proposal>=8192
                    if commit.any():
                        if (not turn_portfolio or not turn_renew or not turn_exchange or
                            not turn_develop or turn_evidence or turn_credit or
                            (head[commit,8]!=0).any() or (proposal[commit]>=32768).any()):
                            raise ValueError("invalid direct program")
                        proposal=np.where(commit,proposal&4095,proposal)
                    if turn_develop:proposal=proposal-4096*(proposal>=4096)
                    if ((choice[:,0]<0).any() or (choice[:,0]>=head[:,3]).any() or (proposal>=head[:,3]).any()
                        or ((choice[:,1]<-1)!=priced).any() or (choice[:,1]<-1000002).any()
                        or ((choice[:,1]>=0)&(head[:,6]!=1)).any() or (proposal==choice[:,0]).any()):
                        raise ValueError("temporal response")
                elif mode in ("prospective","online"):
                    if (choice.shape!=(b,2) or (choice[:,0]<0).any() or (choice[:,1]<-1).any()
                      or (choice>=head[:,3:4]).any() or ((choice[:,1]>=0)&(head[:,6]<1)).any()
                      or (choice[:,1]==choice[:,0]).any()):raise ValueError("invalid prospect packet")
                elif choice.shape!=(b,) or (choice<0).any() or (choice>=head[:,3]).any():raise ValueError("illegal action")
                proc.stdin.write(choice.tobytes())
                rows+=b;step+=1;longest=max(longest,a)
            proc.stdin.close()
            if proc.wait(timeout=10)!=0:raise RuntimeError("engine nonzero exit")
        except BaseException:
            if proc.poll() is None:proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
            raise
    if not np.array_equal(outcomes[:,0],np.arange(begin,n+begin)):raise ValueError("incomplete result")
    if not np.isin(outcomes[:,1],(-2,-1,0,1)).all() or ((outcomes[:,1]==-1)!=(outcomes[:,2]!=0)).any():
        raise ValueError("unresolved treated as a score")
    cfg=json.loads((out/"design.json").read_text())
    if cfg["mode"]!=mode or cfg["seed"]!=seed or cfg["count"]!=count or cfg["offset"]!=start or cfg["roster"]!=ROSTER:
        raise ValueError("wave protocol changed")
    if bool(cfg.get("origin",False))!=bool(origin):raise ValueError("changed origin scope")
    if bool(cfg.get("opening_chance",False))!=bool(opening_chance):raise ValueError("changed opening projection")
    if cfg.get("turn_list_posterior",False)!=turn_list_posterior or cfg.get("turn_list_paired",False)!=turn_list_paired:
        raise ValueError("unexpected public list assignment")
    if cfg.get("turn_common_prior",False)!=turn_common_prior:raise ValueError("belief pairing changed")
    if cfg.get("turn_credit",False)!=turn_credit:raise ValueError("changed completion scope")
    if cfg.get("turn_evidence",False)!=turn_evidence:raise ValueError("different archive contract")
    if cfg.get("turn_portfolio",False)!=turn_portfolio:raise ValueError("different program set")
    if cfg.get("turn_renew",False)!=turn_renew:raise ValueError("different program budget")
    if cfg.get("turn_exchange",False)!=turn_exchange:raise ValueError("different exchange contract")
    if cfg.get("turn_demand",False)!=turn_demand:raise ValueError("different deferred plan contract")
    if cfg.get("turn_program",False)!=turn_program:raise ValueError("different execution contract")
    if cfg.get("turn_develop",False)!=turn_develop:raise ValueError("different proposal contract")
    if cfg.get("turn_settle",False)!=turn_settle:raise ValueError("another settlement")
    if cfg.get("turn_options",False)!=turn_options:raise ValueError("different commitment horizon")
    if cfg.get("turn_critic",False)!=turn_critic or cfg.get("training_critic",False)!=critic_train:raise ValueError("changed critic scope")
    if navigator is not None and scope in ("transit","relay") and cfg.get("transit_prior","").lower()!=sha(policy.transit_prior):
        raise ValueError("unbound response prior")
    if bool(cfg.get("demand_pair",False))!=bool(getattr(policy,"test_reserve",False)):
        raise ValueError("resource role assignment")
    if (cfg.get("time_policy") or "").lower()!=(sha(time_policy) if time_policy is not None else ""):
        raise ValueError("unmatched time policy")
    if bool(cfg.get("adaptive_terminal",False))!=adaptive:
        raise ValueError("unmatched continuation policy")
    if bool(cfg.get("outcome_options",False))!=outcome_options:
        raise ValueError("different outcome targeting")
    if bool(cfg.get("future_exchange",False))!=future:
        raise ValueError("future policy mismatch")
    if bool(cfg.get("neural_transfer",False))!=teaching:raise ValueError("neural transfer reference mismatch")
    if bool(cfg.get("public_cohorts",False))!=cohorts:raise ValueError("inventory mode")
    if bool(cfg.get("future_square",False))!=square:raise ValueError("missing square marker")
    if bool(cfg.get("paired_switchback",False))!=switch:raise ValueError("missing switch marker")
    if bool(cfg.get("terminal_ballot",False))!=terminal_ballot:raise ValueError("missing terminal ballot")
    if terminal_ballot and bool(cfg.get("blind_jury",False))!=blind_jury:raise ValueError("incorrect jury split")
    if bool(cfg.get("conditional_jury",False))!=bool(getattr(policy,"conditional_jury",False)):raise ValueError("missing adaptive option")
    if bool(cfg.get("choice_proof",False))!=proof:raise ValueError("missing collector")
    if bool(cfg.get("reply_race",False))!=reply_race:raise ValueError("forecast protocol mismatch")
    if bool(cfg.get("cue_pilot",False))!=cues:raise ValueError("cue pilot mismatch")
    if bool(cfg.get("fallback_bridge",False))!=fallback:raise ValueError("missing fallback protocol")
    if bool(cfg.get("use_program",False))!=use_program:raise ValueError("missing use program")
    if bool(cfg.get("forward_bridge",False))!=forward_bridge:raise ValueError("mismatched bridge")
    if bool(cfg.get("patient_bridge",False))!=patient_bridge:raise ValueError("mismatched horizon")
    if bool(cfg.get("common_outcomes",False))!=covering:raise ValueError("mismatched common outcomes")
    if bool(cfg.get("audit_nomination",False))!=audit_nomination:raise ValueError("mismatched nomination")
    if bool(cfg.get("reactive_window",False))!=reactive:raise ValueError("missing second window")
    if bool(cfg.get("linked_route",False))!=route:raise ValueError("unreported continuation")
    if bool(cfg.get("extended_confirmation",False))!=appeal:
        raise ValueError("extended confirmation was not in effect")
    if bool(cfg.get("contested_window",False))!=contested:
        raise ValueError("changed contested protocol")
    if (cfg.get("query_map") or "").lower()!=(sha(map_file) if map_file is not None else ""):
        raise ValueError("wrong transaction map")
    if bool(cfg.get("settlement_panel",False))!=settlement_panel:raise ValueError("settlement mode")
    if bool(cfg.get("transaction_panel",False))!=panel:
        raise ValueError("changed transaction panel")
    if bool(cfg.get("revisable_exchange",False))!=revisable:
        raise ValueError("changed exchange scope")
    if bool(cfg.get("paired_menu",False))!=paired_menu:
        raise ValueError("different timing menu")
    if bool(cfg.get("sibling_proof",False))!=siblings_after:raise ValueError("changed sibling observation mode")
    if navigator is not None and cfg.get("terminal_scope","direct")!=scope:
        raise ValueError("mismatched future execution scope")
    if cfg.get("terminal_budget",0)!=(limit if navigator is not None else 0):
        raise ValueError("changed terminal search budget")
    if navigator is not None and cfg.get("terminal_prior","").lower()!=sha(navigator):
        raise ValueError("changed terminal prior")
    if cfg.get("turn_reconsider",False)!=reconsider:raise ValueError("changed follow-up scope")
    if bool(cfg.get("yoked",False))!=bool(yoked):raise ValueError("changed pairing")
    if bool(cfg.get("basket",False))!=bool(basket):raise ValueError("changed basket scope")
    if bool(cfg.get("reserve",False))!=bool(reserve):raise ValueError("changed reservation scope")
    if bool(cfg.get("single_source",False))!=bool(same_source) or bool(cfg.get("compact",False))!=bool(compact):
        raise ValueError("changed source or archive scope")
    if bool(cfg.get("transfer",False))!=bool(transactions):raise ValueError("changed transaction view")
    if bool(cfg.get("repeat_transactions",False))!=bool(repeat_transactions):raise ValueError("changed commitment scope")
    if bool(cfg.get("revisit",False))!=(revisit is not None):raise ValueError("changed replay scope")
    if mode in ("paired","frontier","prospective"):
        verify_siblings(out,begin,n,siblings,cfg,outcomes)
    timing=dict(steps=step,rows=rows,games=n,unknown=int((outcomes[:,1]==-1).sum()),max_menu=longest,
                seconds=time.monotonic()-elapsed)
    save(out/"timing.json",timing)
    return outcomes,timing


def verify_siblings(out,begin,n,siblings,cfg,outcomes):
    """Post-game receipt: sibling evaluation is separate from policy inputs."""
    if cfg.get("siblings")!=siblings or cfg.get("train_cells")!=272 or siblings<2:
        raise ValueError("paired schedule changed")
    with (out/"games.jsonl").open() as f:
        games=sorted((json.loads(line) for line in f),key=lambda x:x["id"])
    if len(games)!=n or n%siblings: raise ValueError("missing paired game")
    for j,t in enumerate(games):
        if (t["id"]!=begin+j or t["arm"]!=j%siblings or t["i"]!=(begin+j)//siblings or
            t.get("score") is not None or t["winner"]!=outcomes[j,1]):
            raise ValueError("paired result mismatch")
        if j%siblings and any(t[k]!=games[j-1][k] for k in ("deck0","deck1","shuffle","first")):
            raise ValueError("nonmatching sibling world")
    if not cfg.get("revisit") and n>=272*siblings and len({(x["deck0"],x["deck1"],x["first"]) for x in games})!=272:
        raise ValueError("missing train cell")


def inputs(head,slab,e,a,device):
    x=slab.to(device,non_blocking=True)
    b=len(head)
    sp=16+e*52
    g=x[:,:16]
    ent=x[:,16:sp].view(b,e,52)
    legal=x[:,sp:].view(b,a,172)
    q=torch.from_numpy(head).to(device,non_blocking=True)
    ep=torch.arange(e,device=device)[None]>=q[:,2:3]
    ap=torch.arange(a,device=device)[None]>=q[:,3:4]
    return g,ent,legal,ep,ap,q


def direct(model,g,ent,legal,ep,ap,m):
    seq,mem=model.state_encoder(g,ent,prev_memory=m,entity_pad_mask=ep)
    logits,_=model.public_actions(seq[:,0,:],legal,legal_pad_mask=ap,with_pairs=False,global_vec=g,entity_feats=ent,entity_pad_mask=ep)
    return logits,mem,seq[:,0,:]


class Greedy:
    def __init__(self,left,right,n,device):
        self.left=left.eval()
        self.right=right.eval()
        self.device=device
        self.m=torch.zeros((n*2,left.cfg.d_model),device=device)
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        g,en,ac,ep,ap,q=inputs(head,slab,e,a,self.device)
        idx=2*q[:,0]+q[:,1]
        mem=self.m[idx]
        answer=torch.zeros(len(head),device=self.device,dtype=torch.int32)
        for side,model in enumerate((self.left,self.right)):
            ids=torch.from_numpy(np.flatnonzero(((head[:,0]&1)^head[:,1])==side)).to(self.device)
            if ids.numel()==0:continue
            scores,next_mem,_=direct(model,g[ids],en[ids],ac[ids],ep[ids],ap[ids],mem[ids])
            self.m[idx[ids]]=next_mem
            answer[ids]=scores.argmax(-1).int()
        return answer.cpu().numpy()


def wire_probe(out,bank,table,model,device):
    checks=menus=0; discrepancy=0.0
    rng=np.random.default_rng(712)
    f=None
    def choose(step,head,slab,e,a):
        nonlocal checks,menus,discrepancy,f
        if f is None:f=(out/"wire_probes.jsonl").open()
        for i,h in enumerate(head):
            if step>=4 and i:break
            ob=json.loads(f.readline())
            if (ob["round"],ob["i"])!=(step,i):raise ValueError("probe alignment")
            state=ob["actor_state"]
            assert_no_hidden_leakage(state)
            g,entities=encode_actor_state(state,bank)
            legal=encode_legal_actions(ob["legal_set"],state,bank)
            fresh=torch.zeros_like(slab[i])
            fresh[:16]=g;fresh[16:16+52*len(entities)]=entities.flatten()
            off=16+e*52
            fresh[off:off+172*len(legal)]=legal.flatten()
            err=(slab[i]-fresh).abs()
            if len(entities)!=h[2] or len(legal)!=h[3] or err.max()>2e-6:
                raise ValueError(f"wire mismatch round={step} row={i} col={int(err.argmax())} max={float(err.max())}")
            discrepancy=max(discrepancy,float(err.max()))
            checks+=1;menus+=len(legal)
        return rng.integers(0,head[:,3],dtype=np.int32)
    try:
        outcomes,timing=game_stream(out,bank,table,72201,16,16,3,"probe",choose)
    finally:
        if f is not None:f.close()
    if checks<64 or timing["unknown"]:raise ValueError("insufficient complete probes")
    return dict(checks=checks,actions=menus,max_error=discrepancy,**timing)


if __name__=="__main__":
    torch.set_num_threads(1)
    from argparse import ArgumentParser
    p=ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--rules",type=Path,required=True)
    p.add_argument("--left",type=Path,required=True)
    p.add_argument("--right",type=Path,required=True)
    p.add_argument("--reference",type=Path,required=True)
    a=p.parse_args()
    d=a.out;d.mkdir()
    bank=V8RuleBank.from_json(a.rules)
    table=d/"semantics.bin";semantics(table,bank)
    device="cuda"
    left,lmeta=load_v8_checkpoint(a.left,device);right,rmeta=load_v8_checkpoint(a.right,device)
    verify_rule_compatibility(bank,None,ckpt_meta=lmeta);verify_rule_compatibility(bank,None,ckpt_meta=rmeta)
    wire=wire_probe(d/"probe",bank,table,left,device)
    print("WIRE",wire,flush=True)
    policy=Greedy(left,right,2*98,device)
    samples,timing=game_stream(d/"trial",bank,table,98121314,98,64,3,"eval",policy)
    base={}
    for f in sorted(a.reference.glob("matches_*/games.jsonl")):
        for line in f.open():
            g=json.loads(line)
            base[g["i"],g["lseat"]]=g
    cmp={k:0 for k in ["schedule","outcome","steps"]}
    for l in (d/"trial/games.jsonl").open():
        g=json.loads(l)
        ref=base[g["i"],g["lseat"]]
        cmp["schedule"]+=int(all(ref[k]==g[k] for k in ("deck0","deck1","first","shuffle","lseat","i")))
        cmp["outcome"]+=int(ref.get("score")==g.get("score"))
        cmp["steps"]+=int(ref["step"]==g["step"])
    if cmp["schedule"]!=len(samples) or cmp["outcome"]<.95*len(samples) or timing["unknown"]:
        raise ValueError(f"batch drift {cmp} {timing}")
    save(d/"check.json",dict(wire=wire,parity=cmp,run=timing))
    print("CROSSOVER",cmp,timing,flush=True)

