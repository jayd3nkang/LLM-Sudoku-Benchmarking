"""
Recompute every score in results/raw/*.jsonl from the saved replies, e.g. after
a parser fix. No model calls. Rewrites the files in place (keeps a .bak copy).

  python rescore.py
"""
import glob, json, shutil
from score import score, parse_grid, constraint_check

recs = {}
for path in glob.glob("data/test_*.jsonl"):
    for line in open(path):
        r = json.loads(line)
        recs[r["id"]] = r

for path in sorted(glob.glob("results/raw/*.jsonl")):
    shutil.copy(path, path + ".bak")
    out, changed = [], 0
    for line in open(path):
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("error") or not row.get("turns"):
            out.append(row)
            continue
        rec = recs[row["id"]]
        for t in row["turns"]:
            reply = t.get("content", t.get("reply", ""))
            new = score(rec["puzzle"], rec["solution"], reply)
            changed += new != t.get("scores")
            t["scores"] = new
            if "constraints" in t:
                t["constraints"] = constraint_check(parse_grid(reply), rec["puzzle"])
        row["final"] = row["turns"][-1]["scores"]
        out.append(row)
    with open(path, "w") as f:
        for row in out:
            f.write(json.dumps(row) + "\n")
    print(f"{path}: {len(out)} rows, {changed} turn scores changed")