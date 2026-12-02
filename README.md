12/1 versions: 

**Currently, only open-source models: 
**gpt-oss-20b (OpenAI) -->	reasoning	
Qwen3.8-27B, thinking on (Alibaba) -->	reasoning	
Qwen3.8-27B, thinking off -->	non-reasoning	
Llama-3.1-8B-Instruct (Meta) -->	non-reasoning	

**Four different types of prompts: 
**1. zeroshot: puzzle + rules in plain English, one answer (the paper's prompt)
2. logic: same, plus the rules as logic formulas, all at once, one answer
3. staged: the same rules + formulas, but one rule per turn over 4 turns
4. logic_multi: all rules + formulas in turn 1, then 3 turns of "check and fix your grid"


**File/code explanations: 
**
Creating dataset
sudoku.py --> HW3 Z3 solver: solves puzzles and checks a puzzle has exactly one solution (Jayden's implementation)
rater.py -->	labels a puzzle's difficulty by the human techniques needed to solve it (easy → fiendish+)
build_dataset.py -->	makes the 2,400 puzzles: random grid, then erase numbers while keeping one solution, then rate difficulty
build_dataset.sh -->	Slurm job that runs build_dataset.py on the HPC
select_testset.py	--> picks the balanced test sets (200 open / 100 frontier) from the 2,400 (like have some easy, some medium, some hard...)

Model running
prompts.py --> the text of every prompt (zeroshot, logic, staged, logic_multi, explain)
run.py --> sends each puzzle to a model with one method, and saves the replies + scores
run_open_model.sh	--> Slurm GPU job helper file: starts the model with vLLM (conda env), then runs run.py for each method
run_z3.sh	--> Slurm CPU job helper file: runs the Z3 baseline

Scoring results
score.py --> finds the final grid in a reply and scores it (full, cell, row, column and box accuracy, etc.)
rescore.py --> rescores the saved replies after a scoring fix, without rerunning models
summarize.py --> prints the results tables (--by stage, --by tier, --turns)
compare.py --> significance test between two methods on the same puzzles (more used to see baseline Z3 vs LLM performance)

Frontier models and open-source models have different testing sets. They are different to reduce costs. 
Reasoning models had a cap of 32k token per turn - some thought more and longer (sometimes hitting the max) so in order to make it fair, I incorporated a ceiling 

