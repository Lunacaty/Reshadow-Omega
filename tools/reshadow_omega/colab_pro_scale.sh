#!/usr/bin/env bash
# Reshadow-Omega Colab GPU (L4 / A100 + High-vCPU) 一键真实训练、全门禁核验与 28 流派生态演化脚本
set -euo pipefail

unset LD_PRELOAD || true
export DOTNET_gcServer=0
export DOTNET_GCHeapHardLimit=0x300000000
export DOTNET_EnableWriteXorExecute=0
export DOTNET_CLI_TELEMETRY_OPTOUT=1

echo '[1/5] 检查并安装 .NET 10 SDK (Linux x64)...'
if [ -x /root/.dotnet10/dotnet ]; then
  export DOTNET_ROOT="/root/.dotnet10"
  export PATH="/root/.dotnet10:$PATH"
elif ! command -v dotnet >/dev/null 2>&1 || ! dotnet --list-sdks | grep -q '^10\.'; then
  wget -q https://dot.net/v1/dotnet-install.sh -O /tmp/dotnet-install.sh
  chmod +x /tmp/dotnet-install.sh
  /tmp/dotnet-install.sh --channel 10.0 --install-dir /root/.dotnet10
  export DOTNET_ROOT="/root/.dotnet10"
  export PATH="/root/.dotnet10:$PATH"
fi

dotnet --version
python3 -c 'import torch; print("PyTorch:", torch.__version__, "CUDA:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")'

echo '[2/5] 编译 Reshadow-Omega C# 仿真与推理内核 (Release)...'
dotnet build game/tools/decksearch/DeckSearch.csproj -c Release -o game/.omega-colab --nologo

echo '[3/5] 运行 Stage 1~3 自检（含 50 局克隆零串扰、12 题残局、PyTorch<->C# SIMD <1e-4 对齐与 GPU 批吞吐）...'
./game/.omega-colab/DeckSearch --self-test
./game/.omega-colab/DeckSearch --stage3-test

echo '[4/5] 运行 Stage 4~5 全阶段神经符号课程学习与零作弊硬门禁考核...'
train_log=$(mktemp)
./game/.omega-colab/DeckSearch --train-omega | tee "$train_log"
run_dir=$(sed -n 's/^Omega training run //p' "$train_log" | tail -n 1)
test -f "$run_dir/candidate.json"
cp "$train_log" "$run_dir/train.log"
export OMEGA_ECOLOGY_WEIGHTS
OMEGA_ECOLOGY_WEIGHTS=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["rnet"])' "$run_dir/candidate.json")

echo '[5/5] 用本次候选权重运行 28 流派探索性生态演化...'
./game/.omega-colab/DeckSearch --run-sv2-01-meta 6
echo "训练产物位于 $run_dir，生态报告位于 game/.omega-work/ecology-*"
