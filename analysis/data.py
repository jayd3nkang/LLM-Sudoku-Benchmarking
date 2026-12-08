"""Load result files and compute metrics."""
import glob, json, os, sys
from math import sqrt

import config as C

sys.path.insert(0, str(C.REPO))
from compare import mcnemar_p
from explain_check import check


def load_runs():
    """{(model_label, method): {puzzle_id: row}}, successful rows only."""
    runs = {}
    for path in glob.glob(C.RESULTS_GLOB):
        parts = os.path.basename(path)[:-6].split("__")
        model, method, suffix = parts[0], parts[1], "__".join(parts[2:])
        for label, key in C.MODELS.items():
            if key == (model, suffix):
                with open(path) as f:
                    rows = [json.loads(l) for l in f if l.strip()]
                runs[label, method] = {r["id"]: r for r in rows if not r.get("error")}
    return runs


def select(run):
    """Apply the STAGES / TIERS filters."""
    return [r for r in run.values()
            if r["stage"] in C.STAGES and (C.TIERS is None or r["tier"] in C.TIERS)]


def wilson(p, n, z=1.96):
    """95% interval for a proportion."""
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, mid - half), min(1, mid + half)


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def tokens(row):
    """Generated tokens over all turns."""
    return sum((t.get("usage") or {}).get("completion", 0) for t in row["turns"])


def outcome(row):
    if row["final"]["full_correct"]:
        return "solved"
    if row["turns"][-1].get("finish_reason") == "length":
        return "hit cap"
    return "wrong grid" if row["final"]["parse_ok"] else "no grid"


def paired_p(a, b):
    """McNemar p on full_correct, over shared puzzles that pass the filters."""
    A = {r["id"]: r["final"]["full_correct"] for r in select(a)}
    B = {r["id"]: r["final"]["full_correct"] for r in select(b)}
    ids = A.keys() & B.keys()
    return mcnemar_p(sum(A[i] and not B[i] for i in ids),
                     sum(B[i] and not A[i] for i in ids))


def explanation_stats(run):
    """Step stats over written steps only, so empty replies don't count as 0%."""
    with open(C.DATA_FILE) as f:
        puzzles = {r["id"]: r for r in map(json.loads, f)}
    res = [check(puzzles[i]["puzzle"], puzzles[i]["solution"], r["turns"][-1]["content"])
           for i, r in run.items()]
    steps = [s for x in res for s in x["steps"]]
    solved = [x for x in res if x["final_correct"]]
    return {
        "solved": mean(x["final_correct"] for x in res),
        "replies with no steps": mean(x["n_steps"] == 0 for x in res),
        "written steps correct": mean(s["correct"] for s in steps),
        "coverage (solved)": mean(x["coverage"] for x in solved),
        "faithful (solved)": mean(x["faithful"] for x in solved),
    }
