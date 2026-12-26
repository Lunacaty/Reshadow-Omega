"""Assemble a private, self-contained Reshadow release from the sealed jobs."""
from pathlib import Path
from io import BytesIO
import hashlib,json,tarfile,sys,os,platform,importlib.metadata
def package(base,tmp):
    release=base/"release/r29";manifest={};directory="reshadow-v8-r29"
    if not all((base/"jobs"/j/"result.code").read_text().strip()=="0" for j in ("e173","e174","e170")):raise ValueError("unsealed")
    with tarfile.open(fileobj=sys.stdout.buffer,mode="w|",format=tarfile.PAX_FORMAT) as out:
        def put(data,key,executable=False):
            sha=hashlib.sha256(data).hexdigest()
            if key in manifest:
                if manifest[key]!=sha:raise ValueError("collision "+key)
                return
            item=tarfile.TarInfo(directory+"/"+key)
            item.size=len(data);item.mode=0o700 if executable else 0o600
            out.addfile(item,BytesIO(data));manifest[key]=sha
        def copy(p,k):
            physical=p.resolve(strict=True)
            if not (physical.is_relative_to(base) or physical.is_relative_to(tmp)) or not physical.is_file():raise ValueError(k)
            put(physical.read_bytes(),k,os.access(physical,os.X_OK))
        for prefix in ("bin","game","roster","tools/reshadow_v8"):
            for p in (release/prefix).rglob("*"):
                if not p.is_file():continue
                if prefix=="bin" and p.suffix not in (".so",".dll",".json",""):raise ValueError(p.name)
                if prefix!="bin" and p.suffix not in (".py",".json"):raise ValueError(p.name)
                copy(p,str(p.relative_to(release)))
        copy(release/"wave.py","ops/wave.py");copy(release/"wave.py","wave.py")
        for name in ("astra_unified01","astra_tresponse01","astra_chance02","astra_scorecard01","astra_tresponse_audit01"):
            for p in (base/name).glob("*.py"):copy(p,"ops/"+p.name)
        for filename in ("e64/gen_081/v8_gen081.pt","e163/inventory.pt","e168/hand.pt","e155/plans.pt","e123/finisher.pt","e167/timeline.pt"):
            copy(tmp/filename,"weights/"+Path(filename).name)
        copy(tmp/"r10-rule-check.json","rules.json")
        for j in ("e170","e173","e174"):copy(tmp/j/"summary.json","receipts/"+j+".json")
        put("\"\"\"Launch the pinned CUDA policy against its frozen reference.\nNo optimization, no network, no saved test seeds and no evaluation replay.\n\"\"\"\nfrom pathlib import Path\nimport json,os,hashlib,argparse,subprocess,sys\n\ndef main():\n    p=argparse.ArgumentParser()\n    p.add_argument(\"--policy\",choices=[\"joined\",\"opening\",\"response\"],default=\"joined\")\n    p.add_argument(\"--seed\",type=int)\n    p.add_argument(\"--out\",type=Path)\n    p.add_argument(\"--count\",type=int,default=784)\n    p.add_argument(\"--workers\",type=int,default=12)\n    p.add_argument(\"--inspect\",action=\"store_true\")\n    a=p.parse_args();here=Path(__file__).resolve().parent\n    m=json.loads((here/\"release.json\").read_text())\n    for key,expected in m[\"sha256\"].items():\n        item=(here/key).resolve()\n        if not item.is_relative_to(here):raise ValueError(\"untrusted path\")\n        with item.open(\"rb\") as f:\n            if hashlib.file_digest(f,\"sha256\").hexdigest()!=expected:raise ValueError(key)\n    print(m[\"name\"],len(m[\"sha256\"]),\"objects verified\",flush=True)\n    if a.inspect:return\n    if not sys.platform.startswith(\"linux\"):p.error(\"this private kit is for the authorized Linux CUDA host only\")\n    if a.seed is None or not 0<a.seed<2147483647 or a.seed in m[\"sealed\"] or not a.out:p.error(\"choose a new deployment seed and output directory\")\n    if not 0<a.workers<=24 or a.count not in (784,1568,2352):p.error(\"use a complete, bounded paired league\")\n    import torch\n    if not torch.cuda.is_available():p.error(\"CUDA is required; no CPU fallback\")\n    dst=a.out.absolute()\n    if dst.exists():p.error(\"new output directory required\")\n    dst.mkdir(parents=True)\n    job=dst/\"progress\";job.mkdir()\n    src,flags={\n        \"opening\":(\"chance_match.py\",[]),\n        \"joined\":(\"coherent_policy.py\",[\"--finish\",\"weights/finisher.pt\",\"--kernel\",\"weights/plans.pt\"]),\n        \"response\":(\"turn_response.py\",[\"--critic\",\"weights/timeline.pt\",\"--test\"])\n    }[a.policy]\n    env=dict(os.environ,PYTHONPATH=str(here),PATH=str(here/\"bin\")+os.pathsep+os.environ[\"PATH\"],\n            OPENBLAS_NUM_THREADS=\"1\",OMP_NUM_THREADS=\"1\",LC_ALL=\"C.UTF-8\")\n    cmd=[sys.executable,\"-B\",\"ops/\"+src,\"--init\",\"weights/v8_gen081.pt\",\"--bank\",\"rules.json\",\n         \"--life\",\"weights/inventory.pt\",\"--hand\",\"weights/hand.pt\",\"--samples\",\"72\",\"--seed\",str(a.seed),\n         \"--job\",str(job),\"--out\",str(dst/\"evidence\"),\"--count\",str(a.count),\"--workers\",str(a.workers),\n         \"--lanes\",str(192 if a.policy==\"response\" else 256),*flags]\n    subprocess.run(cmd,env=env,cwd=here,check=True)\n    post=\"turn_scorecard.py\" if a.policy==\"response\" else \"paired_scorecard.py\"\n    subprocess.run([sys.executable,\"-B\",\"ops/\"+post,\"--out\",str(dst/\"scorecard\"),str(dst/\"evidence\")],\n                   cwd=here,env=env,check=True)\nif __name__==\"__main__\":main()\n".encode(),"run.py")
        put("# Reshadow V8 · R29 研究快照 · 2026-12-12\n\n交给下一位工程师的三个可执行入口，含本轮实际使用的策略权重、估值头、引擎、14 副登记构筑和规则表。私有 Linux x86-64 CUDA 环境使用；EroPC 只作备份和校验。此包不改桌面游戏，也不调用云 API。\n\n| 策略 | 候选 | 同局参照 |\n|---|---|---|\n| opening | 三份首手估价网络 + 72 组独立于真实牌序的均衡补牌估计 | G81 |\n| joined（默认） | opening + E155 产物和用途联选 + E123 整回合兑现 | G81 |\n| response | opening + 三对公共先验推演，走过对手的回应后再用 E167 估值 | opening |\n\nopening 与 joined 不做局中战术试算；换牌仍有抽样积分。response 是另一分支，不叠加 joined。所有模块只依靠引擎自博弈、公开信息和自己的可见手牌。接受测试中的卡名和牌组指标只在结束后的独立观察器里出现。配对报告以完整起手成组，不把多个候选当独立局。\n\n## 启动\n\n1. 解压后在目录运行 `python3 run.py --inspect`，仅校验文件。无需联网。完整运行需要原云环境中支持 CUDA 的 PyTorch、NumPy、Python 3.11+ 和随包提供的 .NET 自包含运行时。\n2. 在**有许可的云端**使用未见种子、新输出目录，例如 `python3 run.py --policy joined --seed 91814671 --count 784 --workers 12 --out /workspace/v8_example_new`。这会实际跑 784 对同洗牌的评估局，输出到新目录。替换示例种子，避免多次调参撞到同一测试集。没有 CPU 训练或自动启动。\n3. 查看 `evidence/summary.json`、`scorecard/evidence.json`；后者记录观察到的机会，不证明不存在其它赢法。历史实验、置信区间和取舍见项目 docs/RESHADOW_V8_PERSISTENT_LOG.md。模型仍是研究版，组合总胜率和单项打法分开验收。\n".encode(),"README.md")
        meta=dict(name="Reshadow V8 R29 + E174",purpose="owner private reproducibility",sha256=manifest,python=platform.python_version(),
             numpy=importlib.metadata.version("numpy"),torch=importlib.metadata.version("torch"),
             sealed=[75029321,75080507,75095419,5589143,5557647,5553331])
        put(json.dumps(meta,indent=2,sort_keys=True).encode(),"release.json")
if __name__=="__main__":package(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())

