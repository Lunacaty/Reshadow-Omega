# Reshadow-Omega V6 本地礼让模式启动脚本（支持随时暂停 & 自动断点续跑）
# 方案 A：瘦身冷启动 1,400 局 (BC 600 + Drills 400 + DAgger 400) + 纯 RL 15,000 局 (15代 × 1,000局)
# 礼让配置：CPU 12/32 线程 + BelowNormal 优先级 + CUDA 2 管线 + batch=128（留足桌面/视频/轻度游戏资源）

$ErrorActionPreference = 'Stop'
Set-Location 'e:\text\reshadow'

$env:OMEGA_PYTHON             = 'E:\Tools\Anaconda3\envs\RagForPhilosophy\python.exe'
$env:OMEGA_USE_CUDA           = '1'
$env:OMEGA_MULTI_GPU          = '0'
$env:OMEGA_DAEMON_FP16        = '1'
$env:OMEGA_CUDA_PIPELINES     = '2'
$env:OMEGA_CUDA_WAIT_US       = '800'
$env:OMEGA_FAST_LEAF_EVAL     = '1'
$env:PYTORCH_CUDA_ALLOC_CONF  = 'expandable_segments:True'

# CPU / 显存礼让参数（改 OMEGA_WORKERS=24 可切换全速夜间模式）
$env:OMEGA_WORKERS            = if ($env:OMEGA_WORKERS) { $env:OMEGA_WORKERS } else { '12' }
$env:OMEGA_TRAIN_BATCH_SIZE   = '128'

# 断点续跑目录（中途 Ctrl+C 或关机，再次运行此脚本自动从已完成的最新一代继续）
$env:OMEGA_RUN_DIR            = 'e:\text\reshadow\game\data\ai\runs\train-v6-15k'

# 方案 A 课程配置：瘦身冷启动 1,400 局 + 15,000 局纯 RL
$env:OMEGA_STAGE4_GAMES       = '600'
$env:OMEGA_DRILLS             = '400'
$env:OMEGA_DAGGER_GAMES       = '400'
$env:OMEGA_STAGE5_GENS        = '15'
$env:OMEGA_STAGE5_GAMES       = '1000'
$env:OMEGA_STAGE5_SIMS        = '16'
$env:OMEGA_STAGE5_EPOCHS      = '4'
$env:OMEGA_STAGE5_LR          = '0.0005'
$env:OMEGA_REPLAY_BC_FRACTION = '0.10'
$env:OMEGA_ANCHOR_KL          = '0.05'

# 真实卡组权重 + 探索配置
$env:OMEGA_REAL_DECK_WEIGHT   = '0.85'
$env:OMEGA_DECK_MUTATE_RATE   = '0.20'
$env:OMEGA_EVAL_BLOCKS        = '32'

# 以 BelowNormal 优先级运行，保证前台看视频/浏览器/轻度游戏流畅不卡顿
$proc = Start-Process -FilePath 'dotnet' `
    -ArgumentList 'tools\decksearch\bin\Release\net10.0\DeckSearch.dll', '--train-omega' `
    -WorkingDirectory 'e:\text\reshadow' `
    -NoNewWindow -PassThru
$proc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
$proc.WaitForExit()
exit $proc.ExitCode
