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
| `explain` | Puzzle + rules; model solves it and explains every step as `r<row>c<col> = <digit> : <reason>`, then gives the final grid | 1 |

### Test sets
| File | Puzzles | Used for |
|---|---|---|
| `data/puzzles_seed0.jsonl` | 2,400 | full generated dataset |
| `data/test_open.jsonl` | 200 | solving experiments, open models |
| `data/test_frontier.jsonl` | 100 (subset of the 200) | solving experiments, frontier models |
| `data/test_explain.jsonl` | 30 (subset of the 100: 15 with 30 clues, 15 minimal) | explanation experiment |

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
| `compare.py` | Significance test (McNemar) between two prompting methods on the same puzzles, e.g. `staged` vs. `logic_multi` for one model |

**Explanation experiment**
| File | Purpose |
|---|---|
| `explain_check.py` | `make-set`: picks the 30 explanation puzzles. `check`: checks every explanation step: is the digit correct, was it forced by simple rules (naked/hidden single) at that moment, does the final grid match the steps, how many empty cells were explained |

### Explanation experiment
```bash
python explain_check.py make-set                                  # -> data/test_explain.jsonl
MODEL=openai/gpt-oss-20b RUN_ARGS="--model-defaults --reasoning-effort medium" \
  METHODS="explain" DATA=data/test_explain.jsonl sbatch run_open_model.sh
python explain_check.py check                                     # summary per model
python explain_check.py check --show <puzzle id>                  # one explanation, step by step
```
Automatic checks cover correctness and whether each step was forced. A subset of explanations is also rated by hand (Yes / Maybe / No for justification, clarity, and educational value, following Maiya et al.).

### Notes
* The frontier test set (100) is a **subset** of the open-model set (200), keeping frontier API costs down. To compare frontier and open models, use the 100 shared puzzles.
* The explanation set (30) is a subset of the frontier set, so explanations can be compared with the same puzzles' solving results.
