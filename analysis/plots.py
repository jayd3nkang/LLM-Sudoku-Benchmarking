"""Draw figures and write summary.csv.
  python plots.py                    # everything
  python plots.py accuracy turns     # selected figures
Add a figure: write a function taking `runs`, then register it in FIGURES.
Needs matplotlib. Settings are in config.py.
"""
import matplotlib
import argparse, csv
import matplotlib.pyplot as plt

matplotlib.use("Agg")

import config as C
import data as D


def solving(runs, model, method):
    """Filtered rows, or [] if the run is missing or smaller than MIN_N."""
    run = runs.get((model, method), {})
    return D.select(run) if len(run) >= C.MIN_N else []


def save(fig, name):
    C.OUT_DIR.mkdir(exist_ok=True)
    fig.tight_layout()
    fig.savefig(C.OUT_DIR / f"{name}.{C.FORMAT}", dpi=C.DPI)
    plt.close(fig)


def grouped_bars(ax, groups, series, value, errors=False):
    """value(group, series) -> (height 0..1, n) or None."""
    w = 0.8 / len(series)
    for j, s in enumerate(series):
        for i, g in enumerate(groups):
            v = value(g, s)
            if v is None:
                continue  # Missing bars are left blank
            p, n = v
            err = None
            if errors:
                lo, hi = D.wilson(p, n)
                err = [[100 * max(0, p - lo)], [100 * max(0, hi - p)]]
            ax.bar(i + j * w, 100 * p, w, color=f"C{j}", yerr=err, capsize=2)
        ax.bar(0, 0, color=f"C{j}", label=s)   # legend entry
    ax.set_xticks([i + 0.4 - w / 2 for i in range(len(groups))], groups)
    ax.set_ylim(0, 105)


def accuracy(runs):
    def value(model, method):
        rows = solving(runs, model, method)
        return (D.mean(r["final"][C.METRIC] for r in rows), len(rows)) if rows else None
    fig, ax = plt.subplots(figsize=(10, 4.5))
    # Wilson intervals only make sense for yes/no metrics
    grouped_bars(ax, list(C.MODELS), C.METHODS, value, errors=C.METRIC == "full_correct")
    ax.set_ylabel(f"{C.METRIC} (%)")
    ax.legend(ncol=len(C.METHODS), fontsize=8)
    save(fig, "accuracy")


def by_stage(runs):
    fig, axes = plt.subplots(1, len(C.MODELS), figsize=(3 * len(C.MODELS), 3.5),
                             sharey=True, squeeze=False)
    for ax, model in zip(axes[0], C.MODELS):
        for method in C.METHODS:
            rows = solving(runs, model, method)
            if rows:
                ys = [100 * D.mean(r["final"][C.METRIC] for r in rows if r["stage"] == s)
                      for s in C.STAGES]
                ax.plot(C.STAGES, ys, marker="o", label=method,
                        color=f"C{C.METHODS.index(method)}")
        ax.set_title(model)
        ax.set_xlabel("clues")
    axes[0][0].set_ylabel(f"{C.METRIC} (%)")
    axes[0][0].legend(fontsize=8)
    save(fig, "by_stage")


def turns(runs):
    fig, axes = plt.subplots(1, len(C.MULTI_TURN), figsize=(5 * len(C.MULTI_TURN), 4),
                             sharey=True, squeeze=False)
    for ax, method in zip(axes[0], C.MULTI_TURN):
        for j, model in enumerate(C.MODELS):
            rows = solving(runs, model, method)
            if rows:
                ys = [100 * D.mean(r["turns"][t]["scores"][C.METRIC] for r in rows)
                      for t in range(len(rows[0]["turns"]))]
                ax.plot(range(1, len(ys) + 1), ys, marker="o", color=f"C{j}", label=model)
        ax.set_title(method)
        ax.set_xlabel("turn")
        ax.set_xticks([1, 2, 3, 4])
    axes[0][0].set_ylabel(f"{C.METRIC} (%)")
    axes[0][0].legend(fontsize=8)
    save(fig, "turns")


def cost(runs):
    """Accuracy against tokens spent: exposes unequal budgets."""
    fig, ax = plt.subplots(figsize=(8, 5))
    marks = "os^Dvx"
    for j, model in enumerate(C.MODELS):
        for k, method in enumerate(C.METHODS):
            rows = solving(runs, model, method)
            if rows:
                ax.scatter(D.mean(map(D.tokens, rows)) / 1000,
                           100 * D.mean(r["final"][C.METRIC] for r in rows),
                           color=f"C{j}", marker=marks[k % len(marks)], s=60,
                           label=f"{model} / {method}")
    ax.set_xlabel("mean generated tokens per puzzle (thousands)")
    ax.set_ylabel(f"{C.METRIC} (%)")
    ax.legend(fontsize=6, bbox_to_anchor=(1.01, 1), loc="upper left")
    save(fig, "cost")


def outcomes(runs):
    kinds = ["solved", "hit cap", "wrong grid", "no grid"]
    keys = [(m, k) for m in C.MODELS for k in C.METHODS if solving(runs, m, k)]
    fig, ax = plt.subplots(figsize=(9, 0.35 * len(keys) + 1.5))
    left = [0] * len(keys)
    for kind in kinds:
        vals = [100 * D.mean(D.outcome(r) == kind for r in solving(runs, *key)) for key in keys]
        ax.barh([f"{m} / {k}" for m, k in keys], vals, left=left, label=kind)
        left = [a + b for a, b in zip(left, vals)]
    ax.invert_yaxis()
    ax.set_xlabel("% of puzzles")
    ax.legend(ncol=4, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, 1))
    save(fig, "outcomes")


def explanations(runs):
    stats = {m: D.explanation_stats(runs[m, "explain"])
             for m in C.MODELS if (m, "explain") in runs}   # ignores MIN_N and filters
    if not stats:
        return
    names = list(next(iter(stats.values())))
    fig, ax = plt.subplots(figsize=(10, 4.5))
    grouped_bars(ax, names, list(stats), lambda g, s: (stats[s][g], 30))
    ax.tick_params(axis="x", labelsize=8)
    ax.set_ylabel("%")
    ax.legend()
    save(fig, "explanations")


def summary_csv(runs):
    C.OUT_DIR.mkdir(exist_ok=True)
    with open(C.OUT_DIR / "summary.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["model", "method", "n", C.METRIC, "mean_tokens", "p_vs_zeroshot",
                      "max_tokens", "model_defaults"])
        for model in C.MODELS:
            for method in C.METHODS:
                rows = solving(runs, model, method)
                if not rows:
                    continue
                base = runs.get((model, "zeroshot"))
                p = D.paired_p(runs[model, method], base) if base and method != "zeroshot" else ""
                out.writerow([model, method, len(rows),
                              round(D.mean(r["final"][C.METRIC] for r in rows), 4),
                              round(D.mean(map(D.tokens, rows))), p,
                              rows[0].get("max_tokens"), rows[0].get("model_defaults")])


FIGURES = {f.__name__: f for f in (accuracy, by_stage, turns, cost, outcomes, explanations)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("figures", nargs="*", help=f"any of: {', '.join(FIGURES)}")
    names = ap.parse_args().figures or list(FIGURES)
    unknown = set(names) - set(FIGURES)
    if unknown:
        ap.error(f"unknown figure(s): {unknown}")
    runs = D.load_runs()
    for name in names:
        FIGURES[name](runs)
    summary_csv(runs)
    print(f"wrote {', '.join(names)} and summary.csv to {C.OUT_DIR}")
