# LLM Sudoku Benchmarking (9×9)

Extends Maiya et al. (Findings of ACL 2025), *Explaining Puzzle Solutions in Natural Language: An Exploratory Study on 6×6 Sudoku*, to 9×9 puzzles. Compares solvers from pure logic (the Homework 3 Z3 solver) to plain prompting, with several prompting methods in between.

## Update — 12/10

### Models (open-source)
| Model | Provider | Type | Token cap per turn |
|---|---|---|---|
| gpt-oss-20b | OpenAI | reasoning (effort: medium) | 32k |
| Qwen3.8-27B (thinking on) | Alibaba | reasoning (effort: medium) | 32k |
| DeepSeek-R1-Distill-Qwen-14B | DeepSeek | reasoning | 32k |
| Qwen3.8-27B (thinking off) | Alibaba | non-reasoning | 32k |
| Llama-3.1-8B-Instruct | Meta | non-reasoning | 32k |
| Mistral-7B-Instruct-v0.3 | Mistral AI | non-reasoning | 32k |

- **Token cap:** reasoning models tend to keep trying and backtracking on hard puzzles, so every reasoning model gets the same 32k-token budget per turn to keep the comparison fair. Llama and Mistral answer directly, so 4k is plenty for them.
- **Sampling:** reasoning models use each model's recommended settings; non-reasoning models use the paper's settings (temperature 0, top-p 0.5).
- **Same weights:** the two Qwen configs share weights, so comparing them isolates the effect of reasoning.
- **Hardware:** models are served locally with vLLM on A100 80GB GPUs. The small models (Llama, Mistral) also fit on A5000 24GB.
- **Baseline:** Z3 (Homework 3 solver), always 100% correct.

### Prompting methods (solving)
| Method | What the model gets | Turns |
|---|---|---|
| `zeroshot` | Puzzle + rules in plain English (the paper's prompt) | 1 |
| `logic` | Same, plus the rules as logic formulas, all at once | 1 |
| `logic_only` | Rules as logic formulas only, no English rule sentences | 1 |
| `staged` | Same rules + formulas, introduced one rule per turn (cell → rows → columns → boxes) | 4 |
| `logic_multi` | All rules + formulas in turn 1, then 3 turns of "check and fix your grid" | 4 |
| `zeroshot_multi` | Plain-English prompt in turn 1, then the same 3 check-and-fix turns | 4 |

What each comparison tests:
- `staged` vs. `logic_multi`: gradual vs. all-at-once rules, with the same number of turns
- `logic_multi` vs. `zeroshot_multi`: do formulas matter when the model checks its work?
- `zeroshot` vs. `logic` vs. `logic_only`: English rules, formulas, or both, in one turn

In multi-turn methods, the model sees its previous replies but not its previous thinking.

### Explanation method
| Method | What the model gets | Turns |
|---|---|---|
| `explain` | Puzzle + rules; model solves it and explains every step as `r<row>c<col> = <digit> : <reason>`, then gives the final grid | 1 |

### Test sets
| File | Puzzles | Used for |
|---|---|---|
| `data/puzzles_seed0.jsonl` | 2,400 | full generated dataset (600 grids × 4 clue levels: 45 / 36 / 30 / minimal) |
| `data/test_open.jsonl` | 200 | solving experiments, open models (50 per clue level, balanced across difficulty tiers, one puzzle per solution grid) |
| `data/test_frontier.jsonl` | 100 (subset of the 200) | solving experiments, frontier models (prepared, not used yet) |
| `data/test_explain.jsonl` | 30 (subset of the 100: 15 with 30 clues, 15 minimal) | explanation experiment |

### Files
**Building the dataset**
| File | Purpose |
|---|---|
| `sudoku.py` | HW3 Z3 solver: solves puzzles and checks that a puzzle has exactly one solution |
| `rater.py` | Labels a puzzle's difficulty by the human techniques needed to solve it (easy → fiendish+), using Sudoku Explainer's technique scores |
| `build_dataset.py` | Makes the 2,400 puzzles: random full grid → erase numbers while keeping a unique solution → save snapshots at 45 / 36 / 30 / minimal clues → rate difficulty → re-verify uniqueness |
| `build_dataset.sh` | Slurm CPU job that runs `build_dataset.py` |
| `select_testset.py` | Picks the balanced test sets (200 open / 100 frontier) from the 2,400 |

**Running models**
| File | Purpose |
|---|---|
| `prompts.py` | Text of every prompt (`zeroshot`, `logic`, `logic_only`, `staged`, `logic_multi`, `zeroshot_multi`, `explain`) |
| `run.py` | Sends each puzzle to a model with one method; saves the replies and scores. Resumes where it left off if a job is cut short |
| `run_open_model.sh` | Slurm GPU job: starts the model with vLLM, then runs `run.py` for each method |
| `run_z3.sh` | Slurm CPU job: runs the Z3 baseline |

**Scoring and results**
| File | Purpose |
|---|---|
| `score.py` | The grader: extracts the final grid from a reply and scores it (full, cell, row, column, box accuracy, etc.). Called by `run.py` on every reply |
| `rescore.py` | Re-grades saved replies after a change to `score.py`, without rerunning models |
| `summarize.py` | Averages the saved scores into tables (`--by stage`, `--by tier`, `--turns`) |
| `compare.py` | McNemar exact test between two prompting methods on the same puzzles, e.g. `staged` vs. `logic_multi` for one model |

**Explanation experiment**
| File | Purpose |
|---|---|
| `explain_check.py` | `make-set`: picks the 30 explanation puzzles. `check`: checks every explanation step: is the digit correct, was it forced by simple rules (naked/hidden single) at that moment, does the final grid match the steps, how many empty cells were explained |

**Environments**
| File | Purpose |
|---|---|
| `env/environment.yml` | CPU env `cosc241_final` (Z3, dataset generation, analysis) |
| `env/vllm.yml` | GPU env `vllm` (vLLM server + `run.py`) |

### How to run
```bash
# dataset (CPU)
sbatch build_dataset.sh
python select_testset.py --data data/puzzles_seed0.jsonl

# one model, several methods (GPU); example: gpt-oss
MODEL=openai/gpt-oss-20b RUN_ARGS="--model-defaults --reasoning-effort medium" \
  METHODS="zeroshot logic logic_only staged logic_multi zeroshot_multi" sbatch run_open_model.sh

# Z3 baseline (CPU)
sbatch run_z3.sh

# results
python summarize.py                 # one row per model × method (check n = 200)
python summarize.py --turns         # multi-turn methods, scores after each turn
python compare.py                   # significance tests between methods
```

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
* DeepSeek-R1 is slow (it often uses the full 32k tokens per turn), so its multi-turn runs take about a day each.
* A run counts as complete when `summarize.py` shows n = 200 for it. Partial runs skew toward easy puzzles, which finish first, so don't report them.
