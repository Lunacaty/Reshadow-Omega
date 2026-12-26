"""Read-only verifier for the bounded 4-game CPU random-genesis PPO smoke v1.

Supply pins recorded independently when the producer/collector were accepted.
This checks an artifact contract, not a signature, a process sandbox, or proof
of what an arbitrary executable did. No training or checkpoint deserialization.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import struct


class Rejected(ValueError):
    pass


def must(ok, message):
    if not ok:
        raise Rejected(message)


def exact(a, b):
    # In particular, do not interpret true as the number 1.
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def read(p):
    def pairs(items):
        d = dict(items)
        must(len(d) == len(items), "duplicate JSON key")
        return d
    return json.loads(p.read_bytes(), object_pairs_hook=pairs)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def digest(x):
    must(isinstance(x, str) and re.fullmatch(r"[0-9A-Fa-f]{64}", x), "invalid SHA-256")
    return x.lower()


def pin(path, expected):
    must(sha(path) == digest(expected), "hash mismatch: " + str(path))


def verify_config(cfg, w):
    g, out = w / "genesis", w / "learner"
    expected = dict(astBank=str(g/"genesis_ast_bank.json"), initCheckpoint=str(g/"genesis.pt"),
                    behaviorRnet=str(g/"genesis.rnet"), trajectories=[str(w/"fresh.otraj")],
                    outDir=str(out), trainerStateOut=str(out/"smoke-trainer.pt"),
                    useCuda=False, requireCuda=False, seed=9216403, dModel=32, nHeads=4,
                    nLayers=1, archVersion=5, epochs=1, batchSize=640, strictValidation=True,
                    enforceRatioGate=True, ratioTol=0.01, advantageBaseline="monte-carlo",
                    valueTargetMode="terminal", usePrivilegedGae=False, privCriticCoef=0,
                    auxCoef=0, beliefCoef=0, slotBeliefCoef=0, beliefCountCoef=0,
                    astConsistencyCoef=0, idResidualL2Coef=0, magnetKlCoef=0,
                    reanalyzePolicyCoef=0, reanalyzeValueCoef=0, useLearnabilityWeight=False,
                    validationFraction=0, exportEmaRnet=False)
    must(exact(cfg, expected), "learner config differs from exact one-batch input/loss/path allowlist")


def genesis_check(m):
    for k, v in dict(schema="omega-random-genesis/v1", seed=20261209, profile="smoke",
                     semantics="ordered", explicitAstParents=True, producer="cpu-random-initialization",
                     parentModels=[], trajectories=[], optimizerSteps=0,
                     architecture=dict(version=5, dim=32, heads=4, layers=1)).items():
        must(k in m and exact(m[k], v), "invalid genesis " + k)
    must(m["runtime"].get("device") == "cpu" and exact(m["runtime"].get("threads"), 1),
         "not the approved CPU genesis")
    digest(m["stateSha256"])
    must(set(m["files"]) == {"genesis.pt","genesis.rnet","genesis_ast_bank.json","genesis_base_vocab.json"},
         "wrong genesis artifacts")
    must(set(m["sourceSha256"]) == {"omega_core.py","gpu_timeslice.py","export_random_genesis.py"},
         "unexpected genesis source set")


def matches_check(m, fp, seed=9216402):
    must(m["protocol"] == "omega-onpolicy-match-evidence-v1", "unsupported match evidence")
    must([digest(m[k]) for k in ("learner","backendIdentity")] == [fp,fp] and
         [digest(x) for x in m["opponents"]] == [fp], "non-genesis actor/opponent")
    backend = "NativeSIMD(v5,d=32,L=1)"
    must(m["backend"] == backend and m["opponentBackends"] == [backend] and
         m["inference"] is None, "unknown actor backend")
    must(exact(m["restoredPrefixes"], 0) and m["matchupSchedule"] is None, "restored prefix/schedule")
    games = m["matches"]
    must(len(games) == 4, "need exactly four terminal matches")
    winners = {}
    for i, a in enumerate(games):
        eid = (seed << 32) | i
        must(exact(a["episode"], eid) and exact(a["lineage"], seed << 32), "episode seed/lineage")
        must(exact(a["learnerSeat"],i%2) and exact(a["firstSeat"],i//2) and exact(a["opponentSlot"],0),
             "wrong seat or opponent slot")
        must(a["resumed"] is False and a["excluded"] is False and
             a["captureSeed"] is None and a["resumeSeed"] is None, "reused or excluded episode")
        must(type(a["winner"]) is int and a["winner"] in (0, 1, -2), "unconfirmed result")
        winners[eid] = a["winner"]
    return winners


def rows_check(p, fp, cards, winners):
    # OTRAJ009 layout (train_policy_ppo._step_dtype_v9 / OmegaOnPolicyTrajectory.WriteFile).
    with p.open("rb") as f:
        header = f.read(100)
        must(len(header)==100 and header[:8]==b"OTRAJ009", "wrong trajectory format")
        n, feat, act, count = struct.unpack_from("<4i",header,8)
        must(n == cards and (feat,act)==(56,28) and 0 < count <= 640, "dimensions/one-batch budget")
        must(digest(header[24:88].decode("ascii"))==fp, "trajectory embedded behavior hash")
        must(struct.unpack_from("<f", header, 88)[0]==1.0, "wrong behavior temperature")
        stride = 22469 + 3 * n
        must(p.stat().st_size == 100 + count * stride, "partial trajectory or trailing data")
        seen = set()
        phases = collections.Counter()
        for _ in range(count):
            row = f.read(stride)
            eid, seat, turn, phase, online, terminal, outcome = struct.unpack_from("<qBhBBBB", row)
            must(eid in winners and seat in (0,1) and phase in (0,1,2) and online==terminal==1,
                 "unrecognized, offline, or nonterminal trajectory row")
            expected = 1 if winners[eid]==-2 else 2 if seat==winners[eid] else 0
            must(outcome==expected and struct.unpack_from("<f",row,28)[0] == expected/2,
                 "row WDL/reward does not match declared engine outcome")
            seen.add((eid,seat))
            phases[phase]+=1
        must(seen == {(eid,i) for eid in winners for i in (0,1)}, "missing seat/episode")
        must(set(phases)=={0,1,2}, "missing main/mulligan/choice smoke coverage")
    return count


def verify(repo, work, genesis_pin, matches_pin, commands_pin, learner_pin, mode="before"):
    repo, w = Path(repo).resolve(strict=True), Path(work).resolve(strict=True)
    must(mode in ("before","archived"), "unknown mode")
    g, t = w/"genesis", w/"fresh.otraj"
    # No outward symlinks/reparse paths/old data in this dedicated run directory.
    for p in w.rglob("*"):
        must(not p.is_symlink() and not (hasattr(p,"is_junction") and p.is_junction()) and
             p.resolve().is_relative_to(w), "linked input/output path")
        must(p.suffix.lower() != ".otraj" or p == t, "unlisted trajectory in isolated directory")
    if mode=="before":
        must(not (w/"learner").exists(), "pre-existing learner directory; use archived only for historical audit")
    cmd_path, mp, gp = w/"commands.json",w/"fresh.otraj.matches.json",g/"manifest.json"
    for p, known in ((gp,genesis_pin),(mp,matches_pin),(cmd_path,commands_pin),
                     (repo/"tools/reshadow_omega/train_policy_ppo.py",learner_pin)):
        pin(p, known)
    genesis, cmd, matches = read(gp),read(cmd_path),read(mp)
    genesis_check(genesis)
    for name, value in genesis["files"].items():
        pin(g/name,value)
    for name, value in genesis["sourceSha256"].items():
        pin(repo/"tools/reshadow_omega"/name,value)
    script = repo/"tools/reshadow_omega/export_random_genesis.py"
    dll = repo/"tools/decksearch/bin/Release/net10.0/DeckSearch.dll"
    bank = repo/"tools/decksearch/models/v6_cloud_20k/sv2_01_ast_bank.json"
    pin(bank,genesis["inputRuleBankSha256"])
    c = cmd["genesis"]
    must(len(c)>0 and c[1:]==["-B",str(script),"--ast-bank",str(bank),"--ast-sha256",
         genesis["inputRuleBankSha256"],"--seed","20261209","--out",str(g),"--profile","smoke",
         "--semantics","ordered"], "undeclared genesis input or flag")
    must(cmd["collect"]==["dotnet",str(dll),"--omega-collect-onpolicy",str(g/"genesis.rnet"),
         str(t),"4","9216402","1.0","0","1","self","0",str(w/"rosters.json")],
         "collector not exact two-seat zero-search fresh self-play")
    sw={repo/Path(k):v for k,v in cmd["software"].items()}
    must(set(sw)=={dll,script,repo/"tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs",
                   repo/"tools/decksearch/Omega/OmegaHistoryPilot.cs"}, "unexpected collector files")
    for p,v in sw.items():
        pin(p,v)
    deck_root=repo/"game/decks/ladder-sv2-01"
    sources=[deck_root/(s+".deck.json") for s in ("9d9b8e6c","ffc56767")]
    deck_pins={repo/Path(k):v for k,v in cmd["deckSources"].items()}
    must(set(deck_pins)==set(sources), "unexpected deck sources")
    ds=[]
    for p in sources:
        pin(p,deck_pins[p]); d=read(p)
        ds.append({"deck":dict(deckId=d["deck_id"],name=d["name"],leaderClan=d["leader_clan"],cards=d["cards"])})
    must(exact(read(w/"rosters.json"),dict(train=ds,heldOutCardIds=[],heldOutCoreCombinations=[])),
         "roster differs from pinned card lists")
    verify_config(read(w/"ppo-config.json"),w)
    fp=digest(genesis["files"]["genesis.rnet"])
    winners=matches_check(matches,fp)
    pin(t,matches["trajectorySha256"])
    n=rows_check(t,fp,len(read(g/"genesis_base_vocab.json")["baseCardIds"]),winners)
    return dict(status="verified-input-contract",mode=mode,schema="omega-bounded-ppo-smoke/v1",
                seats=2,completeGames=len(winners),onlineRows=n,genesisRnetSha256=fp,
                trajectorySha256=matches["trajectorySha256"].lower(),
                scope="Input artifacts only: not attestation of runtime, trained outputs, origin of rules or absence of priors.")


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("repo","run","genesis-pin","matches-pin","commands-pin","learner-pin"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--mode",choices=("before","archived"),default="before")
    a=p.parse_args(argv)
    try:
        result=verify(a.repo,a.run,a.genesis_pin,a.matches_pin,a.commands_pin,a.learner_pin,a.mode)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError, struct.error) as e:
        print(json.dumps({"status":"rejected","reason":str(e)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__=="__main__":
    raise SystemExit(main())