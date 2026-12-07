"""
Summarize results/raw/*.jsonl into tables.

  python summarize.py                    # overall table, one row per model x method
  python summarize.py --by stage         # split by givens stage
  python summarize.py --by tier          # split by difficulty tier
  python summarize.py --turns            # staged method: scores after each turn
"""
import argparse, glob, json, os
from collections import defaultdict

METRICS = ["full_correct", "cell_acc", "row_acc", "col_acc", "box_acc", "parse_ok", "complete",
           "givens_kept", "hit_cap", "ktokens"]


def metric(r, m):
    if m == "ktokens":   # total generated tokens per puzzle, all turns (thousands)
        return sum((t.get("usage") or {}).get("completion", 0) for t in r.get("turns", [])) / 1000
    if m == "hit_cap":   # ran out of tokens on any turn (usually mid-thinking -> no answer)
        return any(t.get("finish_reason") == "length" for t in r.get("turns", []))
    return r["final"].get(m, False)
TURN_NAMES = {"staged": ["cell", "+rows", "+cols", "+boxes"],
              "logic_multi": ["all", "check1", "check2", "check3"],
              "zeroshot_multi": ["all", "check1", "check2", "check3"]}


def load(pattern):
    """Also reports puzzles that only ever errored (e.g. request timeouts):
    they are missing from the tables, which biases accuracy if they're the hard ones."""
    runs = {}
    for path in sorted(glob.glob(pattern)):
        rows = {}
        for line in open(path):
            if line.strip():
                r = json.loads(line)
                if not r.get("error"):
                    rows[r["id"]] = r          # last successful attempt wins
        name = os.path.basename(path)[:-6]
        runs[name] = list(rows.values())
        errored = {json.loads(l)["id"] for l in open(path) if l.strip()} - set(rows)
        if errored:
            print(f"!! {name}: {len(errored)} puzzles only have errors (not in table)")
    return runs


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="results/raw/*.jsonl")
    ap.add_argument("--by", choices=["stage", "tier"], default=None)
    ap.add_argument("--turns", action="store_true")
    a = ap.parse_args()
    runs = load(a.glob)

    if a.turns:
        print(f"{'run':<45}{'turn':>8}{'full':>7}{'cell':>7}{'rowsOK':>8}{'colsOK':>8}{'boxOK':>7}")
        for name, rows in runs.items():
            if not rows or len(rows[0]["turns"]) < 2:
                continue
            for t in range(len(rows[0]["turns"])):
                tt = [r["turns"][t] for r in rows if len(r["turns"]) > t]
                label = TURN_NAMES.get(rows[0].get("method"), [f"t{i+1}" for i in range(9)])[t]
                print(f"{name:<45}{label:>8}"
                      f"{100*mean([x['scores']['full_correct'] for x in tt]):>7.1f}"
                      f"{100*mean([x['scores']['cell_acc'] for x in tt]):>7.1f}"
                      f"{100*mean([x['constraints']['rows_valid'] for x in tt]):>8.1f}"
                      f"{100*mean([x['constraints']['cols_valid'] for x in tt]):>8.1f}"
                      f"{100*mean([x['constraints']['boxes_valid'] for x in tt]):>7.1f}")
        raise SystemExit

    header = f"{'run':<45}{'group':>7}{'n':>5}" + "".join(f"{m[:9]:>11}" for m in METRICS)
    print(header + "\n" + "-" * len(header))
    for name, rows in runs.items():
        groups = defaultdict(list)
        for r in rows:
            groups[r[a.by] if a.by else "all"].append(r)
        order = ["45", "36", "30", "min"] if a.by == "stage" else \
            ["easy", "medium", "hard", "fiendish", "fiendish+"] if a.by == "tier" else ["all"]
        for g in order:
            if g in groups:
                rs = groups[g]
                print(f"{name:<45}{g:>7}{len(rs):>5}" +
                      "".join(f"{(1 if m == 'ktokens' else 100)*mean([metric(r, m) for r in rs]):>11.1f}"
                              for m in METRICS))
    print("\nall numbers are % of puzzles (cell/row/col/box = mean per-puzzle accuracy;"
          " hit_cap = ran out of tokens;\n ktokens = mean generated tokens per puzzle, all turns, in thousands)")