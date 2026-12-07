"""
Run one method x one model over a test set and save raw replies + scores.

Methods:
  z3        HW3 solver baseline (no model needed)
  zeroshot  method 1, single prompt
  logic     method 2, single prompt with logic formulas
  staged    method 4, one constraint family per turn, grid scored after every turn
  logic_multi  control for staged: all rules in turn 1, then 3x "check and fix"
  zeroshot_multi  plain-English prompt, then 3x "check and fix" (no formulas)
  logic_only      rules as formulas only (no English rule sentences), single prompt
  explain   step-by-step explanation (for the explanation analysis)

Any OpenAI-compatible endpoint works: a vLLM server on the cluster, OpenAI,
OpenRouter, DeepSeek, etc. Pass --base-url and the env var that holds the key.

Examples:
  # Z3 baseline
  python run.py --method z3 --data data/test_open.jsonl
  # open model served by vLLM on the same node
  python run.py --method staged --model Qwen/Qwen3.8-27B \
      --base-url http://localhost:8000/v1 --data data/test_open.jsonl
  # same weights, thinking off
  python run.py --method staged --model Qwen/Qwen3.8-27B --no-think ...
  # dry run without any model (checks the plumbing)
  python run.py --method staged --model mock --data data/test_open.jsonl --limit 5

Output: results/raw/<model>__<method>[__nothink].jsonl, one line per puzzle.
Re-running skips puzzles already in the output file (safe to resume after preemption).
"""
import argparse, json, os, random, re, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

import prompts
from score import score, parse_grid, constraint_check


# ---------------------------------------------------------------- backends
class OpenAIBackend:
    def __init__(self, a):
        from openai import OpenAI
        self.client = OpenAI(base_url=a.base_url,
                             api_key=os.environ.get(a.api_key_env, "EMPTY"),
                             timeout=a.timeout, max_retries=0)
        self.a = a

    def chat(self, messages):
        a = self.a
        kw = dict(model=a.model, messages=messages, max_tokens=a.max_tokens)
        if not a.model_defaults:          # paper: temperature 0, top-p 0.5
            kw.update(temperature=a.temperature, top_p=a.top_p)
        extra = {}
        if a.no_think:                    # Qwen-style thinking switch (vLLM)
            extra["chat_template_kwargs"] = {"enable_thinking": False}
        if a.reasoning_effort:
            kw["reasoning_effort"] = a.reasoning_effort
        if extra:
            kw["extra_body"] = extra
        for attempt in range(6):
            try:
                r = self.client.chat.completions.create(**kw)
                m = r.choices[0].message
                reasoning = getattr(m, "reasoning_content", None) or getattr(m, "reasoning", None)
                u = r.usage
                return {"content": m.content or "", "reasoning": reasoning,
                        "finish_reason": r.choices[0].finish_reason,
                        "usage": {"prompt": u.prompt_tokens, "completion": u.completion_tokens}
                        if u else None}
            except Exception as e:
                # a timeout would just happen again (same long generation): don't retry it
                if attempt == 5 or "Timeout" in type(e).__name__:
                    raise
                time.sleep(min(60, 2 ** attempt + random.random()))


class MockBackend:
    """Fake model for testing: answers with the solution, but makes mistakes
    in early staged turns so the per-turn scoring has something to show."""
    def __init__(self, a):
        self.rng = random.Random(0)

    def chat(self, messages):
        sol = self.solution
        g = [r[:] for r in sol]
        turn = sum(m["role"] == "user" for m in messages)
        for _ in range(max(0, 4 - turn) * 3):     # fewer errors each turn
            i, j = self.rng.randrange(9), self.rng.randrange(9)
            g[i][j] = self.rng.randint(1, 9)
        return {"content": "Here you go:\n" + prompts.grid_text(g), "reasoning": None,
                "finish_reason": "stop", "usage": {"prompt": 0, "completion": 0}}


# ---------------------------------------------------------------- methods
def run_z3(rec):
    from sudoku import SudokuSolver
    t = time.time()
    sol = SudokuSolver(rec["puzzle"]).solve()
    reply = prompts.grid_text(sol) if sol else ""
    return {"turns": [{"reply": reply}], "seconds": time.time() - t,
            "final": score(rec["puzzle"], rec["solution"], reply)}


def run_llm(rec, backend, method):
    if isinstance(backend, MockBackend):
        backend = MockBackend(None)
        backend.solution = rec["solution"]
    p = rec["puzzle"]
    user_msgs = prompts.MULTI_TURN[method](p) if method in prompts.MULTI_TURN \
        else [prompts.SINGLE_TURN[method](p)]
    messages, turns = [], []
    t = time.time()
    for msg in user_msgs:
        messages.append({"role": "user", "content": msg})
        out = backend.chat(messages)
        messages.append({"role": "assistant", "content": out["content"]})
        grid = parse_grid(out["content"])
        turns.append({**out, "prompt": msg,
                      "scores": score(p, rec["solution"], out["content"]),
                      "constraints": constraint_check(grid, p)})
    return {"turns": turns, "seconds": time.time() - t, "final": turns[-1]["scores"]}


# ---------------------------------------------------------------- main
def out_path(a):
    name = "z3" if a.method == "z3" else re.sub(r"[^\w.-]+", "_", a.model)
    tag = "__nothink" if a.no_think else ""
    tag += f"__{a.reasoning_effort}" if a.reasoning_effort else ""
    return a.out or f"results/raw/{name}__{a.method}{tag}.jsonl"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True,
                    choices=["z3", "zeroshot", "logic", "logic_only", "staged",
                             "logic_multi", "zeroshot_multi", "explain"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--api-key-env", default="OPENAI_API_KEY")
    ap.add_argument("--data", default="data/test_open.jsonl")
    ap.add_argument("--out", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-tokens", type=int, default=32768)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--top-p", type=float, default=0.5)
    ap.add_argument("--model-defaults", action="store_true",
                    help="don't send temperature/top-p (many reasoning models require this)")
    ap.add_argument("--no-think", action="store_true")
    ap.add_argument("--reasoning-effort", default=None)
    ap.add_argument("--timeout", type=float, default=7200,
                    help="seconds per request; long thinking at 32 parallel requests can take >30 min")
    a = ap.parse_args()
    if a.method != "z3" and not a.model:
        ap.error("--model is required for LLM methods")

    recs = [json.loads(l) for l in open(a.data)]
    if a.limit:   # evenly spaced, so a quick test still covers every stage/tier
        recs = recs[:: max(1, len(recs) // a.limit)][: a.limit]
    path = out_path(a)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    done = set()
    if os.path.exists(path):
        done = {r["id"] for r in map(json.loads, filter(str.strip, open(path)))
                if not r.get("error")}
    todo = [r for r in recs if r["id"] not in done]
    print(f"{path}: {len(done)} done, {len(todo)} to go")

    backend = None
    if a.method != "z3":
        backend = MockBackend(a) if a.model == "mock" else OpenAIBackend(a)

    lock = threading.Lock()
    meta = {k: getattr(a, k) for k in ("method", "model", "no_think", "reasoning_effort",
                                       "temperature", "top_p", "model_defaults", "max_tokens")}

    def job(rec):
        try:
            res = run_z3(rec) if a.method == "z3" else run_llm(rec, backend, a.method)
            err = None
        except Exception as e:
            res, err = None, repr(e)
        row = {"id": rec["id"], "stage": rec["stage"], "tier": rec["tier"],
               "givens": rec["givens"], **meta, "error": err, **(res or {})}
        with lock, open(path, "a") as f:
            f.write(json.dumps(row) + "\n")
        return row

    n_ok = n_full = 0
    with ThreadPoolExecutor(1 if a.method == "z3" else a.workers) as ex:
        for k, fut in enumerate(as_completed([ex.submit(job, r) for r in todo]), 1):
            row = fut.result()
            if row["error"]:
                print(f"  {row['id']}: ERROR {row['error'][:200]}")
                continue
            n_ok += 1
            n_full += row["final"]["full_correct"]
            if k % 10 == 0 or k == len(todo):
                print(f"  {k}/{len(todo)}  fully correct so far: {n_full}/{n_ok}")
    print("errored puzzles are retried if you re-run the same command")