#!/bin/bash
#SBATCH --job-name=sudoku-llm
#SBATCH --partition=gpu-a100-q
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=24:00:00
#SBATCH --output=logs/%x-%j.out
#

set -euo pipefail
eval "$(conda shell.bash hook)"
conda activate vllm

MODEL=${MODEL:?set MODEL=<huggingface id>}
METHODS=${METHODS:-"zeroshot logic staged"}
RUN_ARGS=${RUN_ARGS:-""}
VLLM_ARGS=${VLLM_ARGS:-""}
DATA=${DATA:-data/test_open.jsonl}
LIMIT_ARG=${LIMIT:+--limit $LIMIT}
PORT=$((20000 + SLURM_JOB_ID % 10000))   

export HF_HUB_OFFLINE=1                   
mkdir -p logs results/raw

echo "model=$MODEL methods=$METHODS run_args=$RUN_ARGS vllm_args=$VLLM_ARGS port=$PORT"
nvidia-smi --query-gpu=name,memory.total --format=csv

vllm serve "$MODEL" --port "$PORT" \
  --max-model-len 40960 --gpu-memory-utilization 0.90 \
  $VLLM_ARGS > "logs/vllm-$SLURM_JOB_ID.log" 2>&1 &
VLLM_PID=$!
trap 'kill $VLLM_PID 2>/dev/null || true' EXIT

echo "waiting for vLLM to load the model..."
for i in $(seq 1 180); do                 # up to 30 min
  if curl -sf "localhost:$PORT/v1/models" >/dev/null; then echo "vLLM ready"; break; fi
  if ! kill -0 "$VLLM_PID" 2>/dev/null; then
    echo "vLLM crashed, last lines of logs/vllm-$SLURM_JOB_ID.log:"; tail -30 "logs/vllm-$SLURM_JOB_ID.log"; exit 1
  fi
  sleep 10
done
curl -sf "localhost:$PORT/v1/models" >/dev/null || { echo "vLLM never came up"; exit 1; }

for M in $METHODS; do
  echo "=== $M ==="
  python run.py --method "$M" --model "$MODEL" \
    --base-url "http://localhost:$PORT/v1" \
    --data "$DATA" --workers 32 $LIMIT_ARG $RUN_ARGS
done

python summarize.py