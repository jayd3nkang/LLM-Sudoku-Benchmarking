"""
Explanation experiment: pick puzzles, then check the step-by-step explanations
produced by `run.py --method explain`.

1) Make the explanation set (30 hard puzzles from the frontier subset: 15 with
   30 clues + 15 minimal, mixed tiers):
     python explain_check.py make-set
   -> data/test_explain.jsonl

2) After running the models with --method explain on that file:
     python explain_check.py check                  # summary per model
     python explain_check.py check --show <id>      # one explanation, step by step

What is checked for every step line "r<row>c<col> = <digit> : <reason>":
  correct      the digit matches the solution
  single       at that moment (grid = givens + the model's earlier steps), the digit
               was forced by the simplest rules: the only candidate left in that cell
               (naked single) or the only cell in a row/column/box that can take it
               (hidden single). "correct but not single" = the placement is right but
               needs a harder argument, or was a guess; the written reason decides
               which, so those are the ones to read by hand.
  bad_cell     the step writes into a given or an already-filled cell
And per explanation:
  coverage     share of the empty cells that got a step
  faithful     the FINAL GRID equals what the steps (plus givens) build
  first_error  index of the first wrong step (None if none)
"""
import argparse, glob, json, random, re
from collections import defaultdict

from score import parse_grid

STEP = re.compile(r"r\s*(\d)\s*c\s*(\d)\s*[=:]\s*(\d)\s*[:\-–—]?\s*(.*)", re.I)
UNITS_OF = {}
for r in range(9):
    for c in range(9):
        b = (r // 3) * 3 + c // 3
        UNITS_OF[(r, c)] = [
            [(r, j) for j in range(9)],
            [(i, c) for i in range(9)],
            [((b // 3) * 3 + i, (b % 3) * 3 + j) for i in range(3) for j in range(3)],
        ]


def candidates(grid, cell):
    used = {grid[i][j] for unit in UNITS_OF[cell] for i, j in unit}
    return set(range(1, 10)) - used


def forced_by_single(grid, cell, d):
    cands = candidates(grid, cell)
    if d not in cands:
        return "conflict"            # digit already in that row/col/box
    if len(cands) == 1:
        return "naked_single"
    for unit in UNITS_OF[cell]:
        spots = [x for x in unit if grid[x[0]][x[1]] == 0 and d in candidates(grid, x)]
        if spots == [cell]:
            return "hidden_single"
    return "not_single"


def parse_steps(text):
    text = re.split(r"FINAL GRID", text, flags=re.I)[0]
    steps = []
    for line in text.splitlines():
        m = STEP.search(line.strip().lstrip("-*0123456789.) ").strip())
        if m:
            r, c, d, why = int(m[1]) - 1, int(m[2]) - 1, int(m[3]), m[4].strip()
            if 0 <= r < 9 and 0 <= c < 9 and 1 <= d <= 9:
                steps.append((r, c, d, why))
    return steps


def check(puzzle, solution, text):
    grid = [row[:] for row in puzzle]
    blanks = sum(x == 0 for row in puzzle for x in row)
    out_steps, first_error = [], None
    for k, (r, c, d, why) in enumerate(parse_steps(text)):
        s = {"cell": f"r{r+1}c{c+1}", "digit": d, "reason": why}
        if grid[r][c] != 0:
            s.update(bad_cell=True, correct=puzzle[r][c] == d or solution[r][c] == d, kind="already_filled")
        else:
            s.update(bad_cell=False, correct=solution[r][c] == d, kind=forced_by_single(grid, (r, c), d))
            grid[r][c] = d
        if not s["correct"] and first_error is None:
            first_error = k
        out_steps.append(s)
    final = parse_grid(text)
    placed = [s for s in out_steps if not s["bad_cell"]]
    return {
        "n_steps": len(out_steps),
        "coverage": len({s["cell"] for s in placed}) / blanks,
        "step_correct": sum(s["correct"] for s in out_steps) / max(1, len(out_steps)),
        "step_single": sum(s["kind"] in ("naked_single", "hidden_single") for s in out_steps)
                       / max(1, len(out_steps)),
        "correct_not_single": sum(s["correct"] and s["kind"] == "not_single" for s in out_steps),
        "bad_cell": sum(s["bad_cell"] for s in out_steps),
        "first_error": first_error,
        "faithful": final is not None and final == grid,
        "final_correct": final == solution,
        "steps": out_steps,
    }


def make_set(n_per_stage=15, seed=0):
    rows = [json.loads(l) for l in open("data/test_frontier.jsonl")]
    rng = random.Random(seed)
    picked = []
    for stage in ["30", "min"]:
        pool = [r for r in rows if r["stage"] == stage]
        by_tier = defaultdict(list)
        for r in pool:
            by_tier[r["tier"]].append(r)
        for t in by_tier:
            rng.shuffle(by_tier[t])
        while len([p for p in picked if p["stage"] == stage]) < min(n_per_stage, len(pool)):
            for t in sorted(by_tier):
                if by_tier[t] and len([p for p in picked if p["stage"] == stage]) < n_per_stage:
                    picked.append(by_tier[t].pop())
    with open("data/test_explain.jsonl", "w") as f:
        for r in picked:
            f.write(json.dumps(r) + "\n")
    print(f"data/test_explain.jsonl: {len(picked)} puzzles "
          f"({sum(p['stage'] == '30' for p in picked)} with 30 clues, "
          f"{sum(p['stage'] == 'min' for p in picked)} minimal)")


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["make-set", "check"])
    ap.add_argument("--glob", default="results/raw/*__explain*.jsonl")
    ap.add_argument("--show", default=None, help="puzzle id to print step by step")
    a = ap.parse_args()

    if a.cmd == "make-set":
        make_set()
        raise SystemExit

    recs = {json.loads(l)["id"]: json.loads(l) for l in open("data/test_open.jsonl")}
    print(f"{'run':<42}{'n':>4}{'solved':>8}{'faithful':>9}{'coverage':>9}"
          f"{'stepOK':>8}{'single':>8}{'OK!single':>10}{'badcell':>8}{'1stErr':>7}")
    for path in sorted(glob.glob(a.glob)):
        name = path.split("/")[-1][:-6]
        results = []
        for line in open(path):
            r = json.loads(line)
            if r.get("error") or not r.get("turns"):
                continue
            rec = recs[r["id"]]
            res = check(rec["puzzle"], rec["solution"], r["turns"][-1]["content"])
            results.append((r["id"], res))
            if a.show == r["id"]:
                print(f"\n=== {name} {r['id']} ===")
                for k, s in enumerate(res["steps"]):
                    flag = "OK " if s["correct"] else "BAD"
                    print(f"{k:>3} {flag} {s['cell']}={s['digit']} [{s['kind']}] {s['reason'][:90]}")
                print()
        if not results:
            continue
        R = [x for _, x in results]
        print(f"{name:<42}{len(R):>4}"
              f"{100*mean([x['final_correct'] for x in R]):>8.1f}"
              f"{100*mean([x['faithful'] for x in R]):>9.1f}"
              f"{100*mean([x['coverage'] for x in R]):>9.1f}"
              f"{100*mean([x['step_correct'] for x in R]):>8.1f}"
              f"{100*mean([x['step_single'] for x in R]):>8.1f}"
              f"{mean([x['correct_not_single'] for x in R]):>10.1f}"
              f"{mean([x['bad_cell'] for x in R]):>8.1f}"
              f"{mean([x['first_error'] for x in R]):>7.1f}")
    print("\nsolved/faithful/coverage/stepOK/single = %. OK!single and badcell = mean count per"
          " explanation;\n1stErr = mean index of first wrong step among explanations that have one.")