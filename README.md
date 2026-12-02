## Update — 12/1

### Models (open-source only for now)

| Model | Provider | Type |
|---|---|---|
| gpt-oss-20b | OpenAI | reasoning |
| Qwen3.8-27B (thinking on) | Alibaba | reasoning |
| Qwen3.8-27B (thinking off) | Alibaba | non-reasoning |
| Llama-3.1-8B-Instruct | Meta | non-reasoning |

Reasoning models are capped at **32k tokens per turn**. Some models think longer than others (and sometimes hit the cap), so the same ceiling is applied to all of them to keep the comparison fair.

### Prompting methods

| Method | What the model gets | Turns |
|---|---|---|
| `zeroshot` | Puzzle + rules in plain English (the paper's prompt) | 1 |
| `logic` | Same, plus the rules as logic formulas, all at once | 1 |
| `staged` | Same rules + formulas, introduced one rule per turn | 4 |
| `logic_multi` | All rules + formulas in turn 1, then 3 turns of "check and fix your grid" | 4 |

### Files

**Building the dataset**

| File | Purpose |
|---|---|
| `sudoku.py` | HW3 Z3 solver: solves puzzles and checks that a puzzle has exactly one solution |
| `rater.py` | Labels a puzzle's difficulty by the human techniques needed to solve it (easy → fiendish+) |
| `build_dataset.py` | Makes the 2,400 puzzles: random full grid → erase numbers while keeping a unique solution → rate difficulty |
| `build_dataset.sh` | Slurm job that runs `build_dataset.py` on the HPC |
| `select_testset.py` | Picks balanced test sets across difficulty tiers (200 for open models, 100 for frontier models) from the 2,400 |

**Running models**

| File | Purpose |
|---|---|
| `prompts.py` | Text of every prompt (`zeroshot`, `logic`, `staged`, `logic_multi`, `explain`) |
| `run.py` | Sends each puzzle to a model with one method; saves the replies and scores |
| `run_open_model.sh` | Slurm GPU job: starts the model with vLLM (conda env), then runs `run.py` for each method |
| `run_z3.sh` | Slurm CPU job: runs the Z3 baseline |

**Scoring**

| File | Purpose |
|---|---|
| `score.py` | Extracts the final grid from a reply and scores it (full-grid, cell, row, column, box accuracy, etc.) |
| `rescore.py` | Rescores saved replies after a scoring fix, without rerunning models |
| `summarize.py` | Prints results tables (`--by stage`, `--by tier`, `--turns`) |
| `compare.py` | Significance test between two methods on the same puzzles (mainly Z3 baseline vs. LLMs) |

### Notes

- Open and frontier models use **different test sets** (200 vs. 100 puzzles) to keep frontier API costs down, so their numbers aren't directly comparable puzzle-for-puzzle.
