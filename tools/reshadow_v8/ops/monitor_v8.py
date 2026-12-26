"""Read-only, aggregated V8 view including the approved brief over the already authorised legacy dashboard.
No new public listener: publish only on the existing loopback origin.
"""
import argparse
import datetime as dt
import shutil
import http.server
import json
import math
import os
from pathlib import Path
import re
import subprocess
import threading
import time
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parents[1]
TMP = Path("/dev/shm") / BASE.name
LOCAL = dt.timezone(dt.timedelta(hours=8))
TAGS = re.compile(r"e[0-9]{2,4}[a-z]?")
def read(p, default=""):
    try:
        with p.open("rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - 98304))
            return f.read().decode("utf-8", "replace")
    except (FileNotFoundError, OSError):
        return default


def doc(path):
    try:
        return json.loads(read(path))
    except (ValueError, OSError):
        return {}


def numeric(d, keys):
    return {k: d[k] for k in keys if type(d.get(k)) in (float, int) and math.isfinite(d[k])}


def stamp(t):
    return dt.datetime.fromtimestamp(t, LOCAL).strftime("%m-%d %H:%M:%S") if t else None


def mtime(p):
    try:
        return p.stat().st_mtime
    except OSError:
        return 0


def life(job):
    try:
        pid = int(read(job / "pid").strip())
        proc = Path("/proc") / str(pid)
        args = (proc / "cmdline").read_bytes()
        return str(job).encode() in args and (proc / "stat").read_text().split(") ", 1)[1][:1] != "Z"
    except (OSError, ValueError, IndexError):
        return False


def lines(p):
    # Count complete JSONL records, never deserialize their contents or expose them.
    try:
        with p.open("rb") as f:
            return sum(s.count(b"\n") for s in iter(lambda: f.read(1024 * 1024), b""))
    except OSError:
        return 0


def report(job):
    tag, log = job.name, read(job / "run.log")
    alive = life(job)
    exit_code = read(job / "result.code").strip()
    status = "运行中" if alive else ("已完成" if exit_code == "0" else ("异常结束" if exit_code else "未检测到进程"))
    targets = [int(v) for v in re.findall(r"--roots\s+([0-9]+)", log)]
    dirs = sorted((TMP / tag).glob("gen_[0-9][0-9][0-9]"))
    d = dirs[-1] / "data" if dirs else TMP / tag
    g = int(d.parent.name[4:]) if dirs else 0
    a = doc(d / "collection_accounting.json")
    budget = a.get("RequestedRoots", targets[-1] if targets else None)
    progress = min(lines(d / "frontier" / f"seat{i}.jsonl") for i in (0,1)) if (d / "frontier/seat1.jsonl").exists() else None
    if a:
        progress = a.get("StartedRoots")
    steps = re.findall(r"epoch=(\d+)/(\d+) train_n=(\d+) val_n=(\d+) blind_n=(\d+) loss=([0-9.]+) build=([0-9.]+) exec=([0-9.]+) select=([0-9.]+)", log)
    snapshots = [x for x in dirs if next(x.glob("v8_gen*.pt"), None)]
    phase = "采集 · 自然前缀与配对" if not a else "训练 / 校验"
    if snapshots and snapshots[-1] == d.parent:
        phase = "已生成权重"
    if not alive and status != "已完成":
        phase = "待纠偏"
    files = [job / "run.log", job / "stamps", job / "result.code", d / "frontier/seat1.jsonl",
             d / "collection_accounting.json", d / "rule_index.json", job / "public.json"]
    touched = max(map(mtime, files))
    error = None
    if status == "异常结束":
        error = "作业非零退出"
        for needle, label in (("CUDA out of memory", "显存不足"), ("No space left", "磁盘不足"),
                              ("No non-tie", "自然非平局完整路线不足"), ("Missing completed", "分层完整路线不足"),
                              ("missing_source_session", "前缀记忆校验失败"),
                              ("rules_hash", "规则一致性待核对"), ("RuntimeError", "运行时校验未通过"),
                              ("ValueError", "数据校验未通过")):
            if needle in log[-3000:]:
                error = label
                break
    out = dict(job=tag, status=status, phase=phase, alive=alive, update=stamp(touched), age_sec=int(time.time()-touched),
               generation=g, roots=progress, requested=budget, snapshots=len(snapshots), error=error,
               **numeric(a, ("ComparedRoots", "TrainableExecSamples", "TrainableSelectSamples", "ValidPairsTotal",
                             "StudentCalls", "OpponentCalls", "TruncatedRoots", "ConditionalSucceeded")))
    if len(dirs)>1:
        prev = doc(dirs[-2]/"data"/"collection_accounting.json")
        if prev:
            out["previous"] = numeric(prev, ("StartedRoots","TrainableExecSamples","TrainableSelectSamples","ValidPairsTotal"))
    if steps:
        ep, ne, n, val, blind, loss, build, exe, sel = steps[-1]
        out["latest_epoch"] = dict(epoch=int(ep), epochs=int(ne), train=int(n), val=int(val), loss=float(loss),
                                  build=float(build), execution=float(exe), selection=float(sel))
    # Structured progress for parallel collection/eval. Only known phase codes and scalar counts.
    extra = doc(job / "public.json")
    out.update(numeric(extra, ("generation", "roots", "requested", "snapshots", "ComparedRoots", "ValidPairsTotal",
                               "TrainableExecSamples", "TrainableSelectSamples", "TruncatedRoots", "StudentCalls",
                               "OpponentCalls", "workers", "wins", "draws", "losses", "unknown", "batches", "loss",
                               "ConditionalSucceeded", "routes", "steps", "games")))
    if extra.get("phase") in ("collect", "train", "eval", "replay", "freeze", "done", "gating"):
        out["phase"] = {"collect":"采集 · 自然前缀与配对", "train":"训练 · 优化器更新", "eval":"评估 · 独立起手",
                        "replay":"回放 · 同前缀干预", "freeze":"保存权重与收据", "done":"已完成", "gating":"独立验收"}[extra["phase"]]
    if (job/"superseded").is_file() and not alive:
        out.update(status="主动结束",phase="已切换到 14 套构筑",error=None)
    # Do not hide genuine errors or count restarted work twice.
    if not alive and exit_code not in ("","0") and tag in ("e07","e08") and "AttributeError: 'str' object has no attribute 'open'" in log:
        replacement = BASE/"jobs"/(tag+"a")
        if (life(replacement) and doc(replacement/"public.json").get("batches",0)>0) or read(replacement/"result.code").strip()=="0":
            out.update(status="已恢复",phase="预检路径类型错误，原数据续跑于 "+tag.upper()+"A",error=None,roots=0,requested=384,batches=0)
    if tag=="e34" and not alive and status=="异常结束" and "wave packet too large" in read(d/"arena.stderr"):
        # This is an old failed transport. Never count its partial matches.
        a=doc(TMP/"e34a/summary.json"); b=doc(TMP/"e34b/summary.json")
        if (a.get("n")==b.get("n")==784 and a.get("unknown")==b.get("unknown")==0 and
            all(a.get(k)==b.get(k) for k in ("wins","losses","draws")) and
            all(read(BASE/"jobs"/j/"result.code").strip()=="0" for j in ("e34a","e34b"))):
            out.update(status="已恢复",phase="传输批次过大，E34A/B 完整重放；本批弃用",error=None)
        else: out["error"]="动作菜单批次过宽"
    # Derive roles from a short allowlist; never send command lines to the client.
    spec = read(job/"start.sh")
    release = re.search(r"/release/r(\d{2})\s", spec)
    if release:
        out["rules"] = "换库已洗牌" if int(release[1]) >= 7 else "换库修复前"
    if "--practice natural" in spec:
        out["natural"] = True
        expanded = re.search(r"expanded (\d+) (\d+)", log)
        if expanded: out["natural_rows"] = int(expanded[1])
    out["role"] = next((name for key,name in
        (("open_league.py","同局换座"),("wave_eval.py","裸网换座"),("parallel_v8.py","配对采集"),("parallel_graduate.py","自举采集"),
        ("train_round.py","训练"),("train_variant.py","训练"),("train_policy.py","策略更新"),
        ("snapshot_train.py","策略更新"),("screen_play.py","探索筛选"))
        if key in spec), "自博弈")
    if any(s in spec for s in ("screen_play.py","trajectory_train.py","single_intervention.py")):
        out["role"] = "整局探索" if "--noise episode" in spec else "逐步探索"
        out["selfplay"] = True
        out.update(numeric(extra,("updates","kl","train_rows")))
        if out["alive"] and extra.get("phase") in ("collect","train","freeze"):
            out["phase"]={"collect":"自博弈 · 自然起手","train":"训练 · 终局回报","freeze":"权重校验完成"}[extra["phase"]]
    if "--paired" in spec or "single_intervention.py" in spec:
        out["role"]="同起手 · 终局差分" if "--pair-mix 0.8" in spec else "同起手 · 单局回报"
        out["paired"]=True
        out.update(numeric(extra,("paired_roots","paired_changed")))
    if "single_intervention.py" in spec:
        out["role"]="同局单步干预"
    if "development.py" in spec:
        out["role"] = "独立对照" if "--test" in spec else "跨回合路线采集"
        if "--credit" in spec:
            out["role"] = "延迟结局采集"
        if alive:
            out["phase"]="同起手比较 · 实际局数"
    if "style_eval.py" in spec:
        out["role"]="训练格 · 探索诊断"
        if out["alive"] and extra.get("phase")=="eval":
            out["phase"]="训练格诊断 · 不计入正式验收"
    if "wave_eval.py" in spec:
        out["role"]="独立裸网评估"
    if "mentor_cycle.py" in spec:
        out["role"]="学生自举训练"
        out["snapshots"]=sum(1 for _ in job.glob("g[0-9][0-9][0-9]_train.seal.json"))
        if extra.get("phase")=="eval":
            out["phase"]="独立裸网对照 · 实际局数"
        elif extra.get("phase")=="collect":
            out["phase"]="学生回灌 · 记录完整对局"
        elif extra.get("phase")=="done" and alive:
            out["phase"]="封存本阶段 · 准备下一阶段"
        trend=[]
        for f in sorted(job.glob("g[0-9][0-9][0-9]_test.seal.json"))[-6:][::-1]:
            entry=doc(f)
            if not isinstance(entry,dict): continue
            ev=entry.get("digest")
            if not isinstance(ev,dict):continue
            sample=numeric(ev,("pairs","active_wins","control_wins","active_draws","control_draws","gains","losses","net"))
            if sample.get("pairs",0)>0 and len(sample)==8:
                trend.append(dict(g=int(f.name[1:4]),**sample))
        out["trend"]=trend
    if "native_duel.py" in spec and "mentor_cycle.py" not in spec:out["role"]="独立裸网对照"
    if extra.get("phase") in ("gating","queued") and alive:
        out.update(status="排队中", phase="等待上游封存", waiting=True)
    if not alive and status=="异常结束" and out["status"]=="异常结束":
        out["phase"]="待纠偏"
    # An explicit user stop is not an engine failure or a completed generation.
    # Require a stopped owner, the private marker, and the signed-off status.
    if (not alive and exit_code=="143" and (job/"user_pause.utc").is_file()
            and extra.get("phase")=="paused" and extra.get("user_paused") is True):
        committed=extra.get("last_committed")
        out.update(status="按用户要求暂停",error=None,paused=True,waiting=False)
        if isinstance(committed,int) and committed>0:
            out.update(phase="最后完整权重 G"+str(committed)+" · 后一代未计入",
                       generation=committed,
                       games=int(extra.get("games",0))-int(extra.get("roots",0)))
        else:
            out.update(phase="排队已取消，未开始计算",generation=0)
    return out


def jobs():
    eligible = sorted((p for p in (BASE / "jobs").iterdir() if TAGS.fullmatch(p.name)
                       and p.is_dir() and not p.is_symlink()), key=lambda p: (life(p),mtime(p / "pid")), reverse=True)[:12]
    rows = [report(p) for p in eligible]
    return sorted(rows,key=lambda r: 1 if r.get("waiting") else (0 if r["alive"] else (2 if r.get("paused") else 3)))

V8 = r"""
<style>
#v8core{margin-bottom:18px;background:linear-gradient(120deg,#122940,#101b31 55%);padding:17px;border:1px solid #315470;border-radius:15px}
#v8core h2{font-size:19px;margin:0;color:var(--text);letter-spacing:.2px}
#v8core p{color:#a8bdd7;font-size:12px;margin:6px 0 12px;line-height:1.55}
#v8research{box-sizing:border-box;max-width:100%;margin:12px 0;padding:14px 15px;border-radius:12px;background:#0a182b;border:1px solid #285069;overflow-wrap:anywhere}
#v8research h3{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:4px 10px;font-size:16px;font-weight:600;color:#eff6ff;margin:0 0 9px}
#v8research time{font:12px/1.6 system-ui,sans-serif;color:#9ec7db}
#v8research p{color:#ccdbef;font-size:14px;line-height:1.66;margin:6px 0 0}
#v8research b{color:#63e0c4;font-size:13px;font-weight:600;margin-right:8px;white-space:nowrap}
#v8research p:first-of-type{color:#f2f8ff;font-weight:500}
#v8research p:last-child b{color:#8cbfff}
#v8clock{font:12px/1.65 ui-monospace,monospace;color:var(--cyan)}
#v8cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,286px),1fr));gap:10px}
.v8j{display:flex;flex-direction:column;gap:5px;padding:14px;background:#0c1628;border-radius:10px;border:1px solid #284363;min-width:0;color:#a8bdd7;line-height:1.58;font-size:12px}
.v8j strong{font-size:15px;color:#e6edf7}.v8j b{font:600 16px/1.6 ui-monospace,monospace;color:#60dbc5}.v8j i{height:5px;display:block;border-radius:4px;background:linear-gradient(90deg,#4798ff,#55dfc6)}
#v8log{white-space:pre-wrap;font:12px/1.8 ui-monospace,monospace;margin:10px 0 0;max-height:230px;overflow-y:auto;color:#b6c9e1}
#v8core summary{padding:12px 0 0;cursor:pointer;color:#aad2ff}
@media(max-width:620px){body{padding:10px!important}#v8core{padding:12px}header{gap:8px;flex-wrap:wrap}.title{flex-wrap:wrap}}
</style>
<section id="v8core">
<div id="v8clock">正在核实进程与产物…</div>
<div id="v8summary"></div>
<section id="v8research" aria-labelledby="v8res-title" hidden>
<h3><span id="v8res-title">最新研究日志</span><time id="v8restime"></time></h3>
<p><b>进展</b><span></span></p><p><b>证据</b><span></span></p><p><b>下一步</b><span></span></p>
</section>
<div id="v8cards"></div>
<details><summary>实时日志 · 展开查看最近记录</summary><div id="v8log"></div></details>
<p>自然洗牌 · 14 套天梯构筑。进度按实际完成局数更新，胜负仅统计已结算的候选侧。时间均为 UTC+8。</p>
</section>
<script>
function drawV8(v) {
 const box=document.getElementById('v8cards'), badge=document.getElementById('statusBadge');
 const live=v.jobs.filter(x=>x.alive&&!x.waiting), waiting=v.jobs.filter(x=>x.waiting).length, lines=[], el=(t,text,p)=>{let a=document.createElement(t);a.textContent=text;p.appendChild(a);return a};
 const names={e01:'随机诊断 · 旧线',e02:'对照 · 关闭逆向生成',e03:'逆向生成 · 全配对',e04:'天梯 14 · 关闭逆向',e05:'天梯 14 · 逆向生成',e06:'旧模型 · 天梯诊断',e07:'天梯 14 · 关闭逆向训练',e08:'天梯 14 · 逆向训练',e07a:'天梯 14 · 关闭逆向训练',e08a:'天梯 14 · 逆向训练',e09:'天梯 14 · 裸网互换',e10:'天梯 14 · 计划互换',e11:'天梯 14 · 去条件练习对照',e12:'天梯 14 · 去练习计划互换',e13:'天梯 14 · 双席自举采集',e14:'天梯 14 · 去练习裸网互换',e25:'交互残差 · 对照',e28:'自然根 · 关闭逆向',e29:'自然根 · 开启逆向',e30:'自然训练 · 关闭逆向',e31:'自然训练 · 开启逆向',e32:'终局自博弈 · 基准',e33:'终局自博弈 · 交互残差',e34:'独立席位互换 · 逆向对基准',e34a:'传输重放 · 低并行',e34b:'传输重放 · 动态拆包',e35:'基准 G5 对 G1',e36:'交互 G5 对 G1',e37:'同起手 · 终局差分',e38:'同起手 · 单局回报',e42:'双席 · 直接策略',e43:'双席 · 未来观测预测',e47:'训练格 · 逐步探索诊断',e48:'训练格 · 持续探索诊断',e49:'G25 · 未来预测对基准',e50:'跨回合探索 · 未来预测',e51:'全状态编码与记忆更新',e52:'G49 基准对 G17',e53:'G49 未来预测对基准',e54:'G49 未来预测对 G17',e55:'单步干预 · 其余动态应答',e59:'主线 · 双席终局自博弈',e60:'G49 跨回合扰动对照',e61:'G49 记忆组评测'};
 const nn=x=>x===undefined||x===null?'—':x;
 const pane=document.getElementById('v8research'), news=v.research;
 if(Array.isArray(news)&&news.length===4){
  if(pane.dataset.version!==JSON.stringify(news)){
   document.getElementById('v8restime').textContent=news[0]+' · UTC+8';
   pane.querySelectorAll('p span').forEach((a,i)=>a.textContent=news[i+1]);
   pane.dataset.version=JSON.stringify(news);
  }
  pane.hidden=false;
 } else pane.hidden=true;
 box.replaceChildren();
 const paused=!live.length&&!waiting&&v.jobs.some(x=>x.paused);
 badge.textContent=paused?'已暂停':(live.length?live.length+' 个作业运行中':'暂无运行作业')+(waiting?' · 排队 '+waiting:'');
 badge.className='badge'+(live.length||paused?'':' err');
 document.getElementById('v8clock').textContent='最近同步 '+v.time+' · UTC+8';
 const mini=document.getElementById('v8summary');mini.replaceChildren();
 for(const x of (live.length?live:v.jobs.slice(0,1)))el('span',x.job.toUpperCase()+' · '+(x.alive?(x.requested?nn(x.roots)+' / '+x.requested:x.phase):x.status),mini);
 for(const x of v.jobs) {
  const title=x.job.toUpperCase()+' · '+(names[x.job]||x.role||'自博弈')+' · '+x.status;
  const n=x.paused?'已暂停':x.waiting?'等待中':nn(x.roots)+' / '+nn(x.requested);
  lines.push((x.update||'待采样')+'  '+title+'  G'+x.generation+' · '+x.phase+' · '+n+(x.error?' · '+x.error:''));
  if(!x.alive && (x.status==='已恢复'||x.status==='主动结束'))continue;
  if(!x.alive && box.children.length>=Math.max(1,live.length+waiting))continue;
  const a=el('div','',box);a.className='v8j';
  el('strong',title,a);if(x.rules)el('div',x.rules,a);
  if(x.paused){ el('b',x.phase,a);if(x.selfplay)el('div','完整对局 '+nn(x.games)+' · 已存 '+nn(x.snapshots)+' 个检查点',a); el('div','暂停时间 '+x.update+' (UTC+8)',a);continue; }
  if(x.waiting){ el('div',x.phase+' · 未开始计算',a); continue; }
  el('div','G'+x.generation+' · '+x.phase+' · 已存 '+x.snapshots+' 份权重',a);
  el('b',n+(x.wins!=null||x.selfplay?' 局':x.batches!=null?' 步':' 根'),a);
  if(x.requested&&x.roots!=null){let b=el('i','',a);b.style.width=Math.min(100,100*x.roots/x.requested)+'%'}
  const s=x.TrainableExecSamples===undefined&&x.previous?x.previous:x;
  if(x.natural){
   el('div','只用自然训练行 '+nn(x.natural_rows)+' · 条件练习不入训',a);
  } else if(s.TrainableExecSamples!==undefined){
   el('div',(s===x?'本代':'上代')+'可训练：执行 '+nn(s.TrainableExecSamples)+' · 选择 '+nn(s.TrainableSelectSamples)+' · 验证配对 '+nn(s.ValidPairsTotal),a);
  }
  if(x.workers&&!x.selfplay)el('div','并行 '+x.workers+' 路 · '+(x.wins!=null?'未决 ':'未比较与截断分别为 '+(x.roots-x.ComparedRoots)+' / ')+nn(x.wins!=null?x.unknown:x.TruncatedRoots),a);
  if(x.routes!=null)el('div','完整路线 '+x.routes+' · 引擎步 '+nn(x.steps),a);
  if(x.wins!=null)el('div','胜 / 和 / 负 / 未决：'+[x.wins,x.draws,x.losses,x.unknown].map(nn).join(' / '),a);
  if(x.latest_epoch){let e=x.latest_epoch;el('div','最近训练 '+e.epoch+'/'+e.epochs+' 轮 · '+e.train+' 行 · loss '+e.loss.toFixed(4),a);
    lines.push('    '+x.job.toUpperCase()+' 结构 '+e.build.toFixed(4)+' · 执行 '+e.execution.toFixed(4)+' · 选择 '+e.selection.toFixed(4));}
  if(x.selfplay)el('div','累计对局 '+nn(x.games)+' · 决策 '+nn(x.steps)+' · 未决 '+nn(x.unknown),a);
  if(x.paired&&x.paired_roots!=null)el('div','同起手 '+x.paired_roots+' 对 · 分叉 '+nn(x.ComparedRoots)+' · 终局不同 '+nn(x.paired_changed),a);
  if(x.selfplay&&x.updates!=null)el('div','优化 '+x.updates+' 步'+(x.kl!=null?' · KL '+x.kl.toFixed(4):''),a);
  if(!x.selfplay&&x.loss!=null)el('div','更新 '+nn(x.batches)+' · loss '+x.loss.toFixed(4),a);
  if(x.trend?.length){
   el('strong','最近裸网胜分差 · 同起手对照',a);
   for(const r of x.trend){
    const sign=r.net>0?'+':'';
    el('div','G'+r.g+' · '+r.pairs+' 对 · '+sign+r.net+' 分（'+sign+(r.net*100/r.pairs).toFixed(2)+'%）',a);
   }
   el('div','每胜 1 分，平局各 0.5 分。各代独立洗牌。',a);
  }
  el('div','产物更新 '+(x.update||'—')+(x.alive&&x.age_sec>240?' · 超过 4 分钟未更新':''),a);
  if(x.error)el('div',x.error,a).style.color='var(--red)';
 }
 document.getElementById('v8log').textContent=lines.join('\n')||'等待首笔作业记录';
}
</script>
"""


def page():
    return (r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0b1424">
<title>Reshadow · V8 自博弈</title>
<style>
:root{color-scheme:dark;--text:#e6eef8;--red:#ff9999;--cyan:#81dacb;--muted:#a6b6d0}
*{box-sizing:border-box;min-width:0}
body{background:radial-gradient(ellipse at top left,#142c48,transparent 68%) no-repeat,#081321;color:var(--text);margin:auto;padding:24px;max-width:1080px;font:15px/1.55 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
header{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin:2px 0 13px}
h1{margin:0;font-size:21px;letter-spacing:-.3px}
.badge{display:inline-flex;align-items:center;gap:7px;padding:6px 10px;border-radius:18px;color:var(--cyan);background:#10313a;font-size:12px}
.badge:before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor}
.err{background:#242f44;color:#c8d3e9}
#v8summary{display:flex;gap:5px 13px;flex-wrap:wrap;line-height:1.6;font-size:14px;font-weight:600;color:#dcf3fb}
#v8research{scroll-margin:10px}
#v8cards .v8j{font-size:13px;gap:4px}
#v8cards .v8j i{margin:1px 0 4px}
#v8core #v8log{font:13px/1.75 system-ui,sans-serif;max-height:none}
#v8core summary{font-size:14px;min-height:42px}
#v8core #v8clock{font:12px/1.7 system-ui,sans-serif;margin-bottom:6px}
#hardware{padding:0 3px 16px;color:var(--muted);display:flex;flex-wrap:wrap;gap:5px 18px;font-size:12px}
@media(max-width:620px){h1{font-size:18px}#v8core #v8cards{display:grid;grid-template-columns:minmax(0,1fr)}
 #v8core #v8research{padding:12px;margin:10px 0 12px}
 #v8research h3{font-size:15px}#v8research p{font-size:14px}
 header{margin:0 1px 10px}.badge{font-size:12px;padding:4px 9px} #v8cards .v8j{padding:11px}}
</style>
</head>
<body>
<header><h1>Reshadow · V8</h1><span id="statusBadge" class="badge err">同步中</span></header>
""" + V8 + r"""
<footer id="hardware"></footer>
<script>
async function refresh(){
 const badge=document.getElementById('statusBadge');
 try{
  const response=await fetch('/api/status',{cache:'no-store',signal:AbortSignal.timeout(9000)});
  if(!response.ok)throw Error(response.status);
  const state=await response.json();
  drawV8(state.v8);
  const footer=document.getElementById('hardware');
  footer.replaceChildren();
  const chip=t=>{const n=document.createElement('span');n.textContent=t;footer.append(n)};
  if(state.gpu){chip('GPU '+state.gpu.util+'%');chip('显存 '+state.gpu.mem_used+' / '+state.gpu.mem_total+' MiB');if(state.gpu.temp)chip('温度 '+state.gpu.temp+' ℃')}
  if(state.storage!=null)chip('持久盘可用 '+state.storage+' GiB');
  if(state.working!=null)chip('训练盘可用 '+state.working+' GiB');
  if(state.guard!=null)chip(state.guard?'空间守护在线':'空间守护待核对');
 }catch(e){badge.textContent='同步中断 · 正在重连';badge.className='badge err'}
 finally{setTimeout(refresh,document.hidden?18000:5000)}
}
refresh();
</script>
</body></html>""").encode("utf-8")


def machine():
    x=dict(timestamp=time.time(),storage=round(shutil.disk_usage(BASE).free / (2**30),2),
           working=round(shutil.disk_usage(TMP).free / (2**30),2))
    x["guard"]=time.time()-mtime(BASE/"astra_storage02"/"live.json")<95
    try:
        raw=subprocess.check_output(["nvidia-smi","--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu","--format=csv,noheader,nounits"],timeout=1.5,stderr=subprocess.DEVNULL)
        util,used,total,temp=map(int,raw.splitlines()[0].split(b","))
        x["gpu"]=dict(util=util,mem_used=used,mem_total=total,temp=temp)
    except (ValueError,IndexError,OSError,subprocess.SubprocessError):
        pass
    return x


def mobile_update():
    # Strict three-paragraph extract, never Markdown or arbitrary log paths.
    path = BASE / "ops" / "mobile-summary.json"
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 2048:
            return None
        msg = doc(path)
        if not isinstance(msg, list) or len(msg) != 4 or not all(isinstance(x,str) for x in msg):
            return None
        if not re.fullmatch(r"\d{1,2} 月 \d{1,2} 日 \d{2}:\d{2}",msg[0]):
            return None
        for field in msg[1:]:
            if not re.fullmatch(r"[\u3400-\u9fff0-9A-Za-zαβγΩ，。％%：；、？！「」“”（）+→·.\- −≈]{1,118}",field):
                return None
            if re.search(r"\d{7}|[A-Za-z]{8}|[A-Za-z0-9]{14}|[A-Za-z]\.[A-Za-z]|\d+\.\d+\.\d+|凭据|密钥|口令|密码|私钥|令牌|链接|暗牌|私有|主机",field):
                return None
        return msg
    except (OSError, TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, choices=(8080,18080), default=18080)
    args = ap.parse_args()
    body, lock = page(), threading.Lock()
    cache = {}

    def status():
        with lock:
            if time.monotonic() >= cache.get("expire",0):
                snapshot = machine()
                snapshot["v8"] = {"time": stamp(time.time()), "jobs": jobs(), "research": mobile_update()}
                cache["data"] = json.dumps(snapshot, ensure_ascii=False, allow_nan=False).encode()
                cache["expire"] = time.monotonic()+1.8
            return cache["data"]

    class ReadOnly(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            path = urlsplit(self.path).path
            if path in ("/", "/index.html"):
                payload, mime = body, "text/html; charset=utf-8"
            elif path == "/api/status":
                payload, mime = status(), "application/json; charset=utf-8"
            else:
                return self.send_error(404)
            self.send_response(200)
            for k,v in {"Content-Type":mime,"Content-Length":str(len(payload)),"Cache-Control":"no-store",
                        "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer",
                        "Content-Security-Policy":"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"}.items():
                self.send_header(k,v)
            self.end_headers()
            self.wfile.write(payload)

    status()
    with http.server.ThreadingHTTPServer(("127.0.0.1",args.port),ReadOnly) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()

