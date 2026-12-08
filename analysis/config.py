from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RESULTS_GLOB = str(REPO / "results" / "raw" / "*.jsonl")
DATA_FILE = REPO / "data" / "test_open.jsonl"
OUT_DIR = Path(__file__).resolve().parent / "figures"

# Short label -> (file-name model part, file-name suffix). Comment out to hide a model.
MODELS = {
    "gpt-oss-20b": ("openai_gpt-oss-20b", "medium"),
    "Qwen think": ("Qwen_Qwen3.8-27B", "medium"),
    "Qwen no-think": ("Qwen_Qwen3.8-27B", "nothink"),
    "Llama 8B": ("meta-llama_Llama-3.1-8B-Instruct", ""),
    "DeepSeek 14B": ("deepseek-ai_DeepSeek-R1-Distill-Qwen-14B", ""),
}
METHODS = ["zeroshot", "logic", "staged", "logic_multi"]
MULTI_TURN = ["staged", "logic_multi"]

METRIC = "full_correct"  # or cell_acc, row_acc, col_acc, box_acc, parse_ok, givens_kept
STAGES = ["45", "36", "30", "min"]   # restrict to e.g. ["30", "min"] for hard puzzles
TIERS = None             # None = all, or e.g. ["fiendish", "fiendish+"]
MIN_N = 100              # hide solving runs with fewer puzzles (partial runs)
FORMAT = "png"
DPI = 160
