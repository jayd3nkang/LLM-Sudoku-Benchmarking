#!/bin/bash
#SBATCH --job-name=sudoku-z3
#SBATCH --partition=cpu-dense-preempt-q
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --requeue
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
eval "$(conda shell.bash hook)"
conda activate cosc241_final

python run.py --method z3 --data data/test_open.jsonl
python summarize.py --glob "results/raw/z3__*.jsonl"