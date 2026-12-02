"""
Are the differences between methods real? Paired test on the same puzzles.
Mostly for debugging 

For two runs on the same puzzle set, count the puzzles only A solved (a) and only
B solved (b). McNemar's exact test: under "no difference", each of those a+b
puzzles is a coin flip, so p = two-sided binomial test of a vs b.

  python compare.py                                  # all method pairs within each model
  python compare.py --by stage                       # also per stage
  python compare.py --a <runA> --b <runB>            # one specific pair
"""
import argparse, itertools
from math import comb
from collections import defaultdict
from summarize import load


def mcnemar_p(a, b):
    n = a + b
    if n == 0:
        return 1.0
    k = min(a, b)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def compare(ra, rb, group=None):
    A = {r["id"]: r for r in ra if group is None or r["stage"] == group}
    B = {r["id"]: r for r in rb if group is None or r["stage"] == group}
    ids = A.keys() & B.keys()
    sa = sum(A[i]["final"]["full_correct"] for i in ids)
    sb = sum(B[i]["final"]["full_correct"] for i in ids)
    only_a = sum(A[i]["final"]["full_correct"] and not B[i]["final"]["full_correct"] for i in ids)
    only_b = sum(B[i]["final"]["full_correct"] and not A[i]["final"]["full_correct"] for i in ids)
    return len(ids), sa, sb, only_a, only_b, mcnemar_p(only_a, only_b)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="results/raw/*.jsonl")
    ap.add_argument("--by", choices=["stage"], default=None)
    ap.add_argument("--a"), ap.add_argument("--b")
    args = ap.parse_args()
    runs = load(args.glob)

    if args.a and args.b:
        pairs = [(args.a, args.b)]
    else:   # every pair of methods within the same model config
        cfg = defaultdict(list)
        for name in runs:
            model, method, *rest = name.split("__")
            if model != "z3":
                cfg[(model, tuple(rest))].append(name)
        pairs = [p for names in cfg.values() for p in itertools.combinations(sorted(names), 2)]

    groups = [None] + (["45", "36", "30", "min"] if args.by else [])
    print(f"{'A':<40}{'B':<40}{'stage':>6}{'n':>5}{'A%':>7}{'B%':>7}{'onlyA':>7}{'onlyB':>7}{'p':>8}")
    for a, b in pairs:
        for g in groups:
            n, sa, sb, oa, ob, p = compare(runs[a], runs[b], g)
            if n:
                star = " *" if p < 0.05 else ""
                print(f"{a:<40}{b:<40}{g or 'all':>6}{n:>5}{100*sa/n:>7.1f}{100*sb/n:>7.1f}"
                      f"{oa:>7}{ob:>7}{p:>8.3f}{star}")
    print("\n* = p < 0.05 (McNemar exact, paired on the same puzzles). onlyA/onlyB = puzzles"
          " solved by one run but not the other; only these count toward the test.")