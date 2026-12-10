## 1. *accuracy*: model and method vs percentage solved.
![Accuracy by model and method](./figures/accuracy.png)

Bars show the share of puzzles fully solved, with 95% confidence intervals. The gaps between models are much larger than the gaps between methods. A missing bar means there's no full run, not a score of zero; a bar at zero (Llama) is a real zero.



## 2. *outcomes*: model and method vs percentage solved + fail mode.
![Outcomes and failure modes](./figures/outcomes.png)

Each bar splits into solved, hit the token cap, wrong grid and no grid. Qwen thinking fails only by hitting the cap. Qwen no-think, Llama and DeepSeek mostly return wrong grids. A bigger budget might help the first, but I might not help for the latter.

## 3. *by_stage*: performance vs clues available.
![Performance by puzzle stage](./figures/by_stage.png)

There's one panel per model, going from 45 clues to minimal. The reasoning models stay near the top at 45 clues and drop mostly at 30 or minimal. Qwen no-think falls much sooner, from 100% to near zero (zeroshot and logic). Differences between methods only show up once puzzles are hard enough.

## 4. *turns*: do extra turns help?
![Accuracy across turns](./figures/turns.png)

  - In staged, gpt-oss rises from 50% to 91.5% and Qwen thinking from 7.5% to 75.5%. Early turns haven't given all the rules yet, so a rise is expected. gpt-oss starting at 50% reflects the it might be already using its prior knowledge of Sudoku before we give all rules.
  - In logic_multi, gpt-oss goes from 84% to 96.5% and Qwen from 75.5% to 92%. Additional turns raised accuracy by giving puzzles with no initial answer another attempt with a new token budget.

## 5. *cost*: what does each result cost?
![Accuracy versus token cost](./figures/cost.png)
The x-axis is generated tokens per puzzle and the y-axis is accuracy. Color is the model and shape is the method. logic_multi scores higher than zeroshot for gpt-oss and Qwen thinking, but uses over twice the tokens. Qwen staged uses the most tokens of any Qwen method and still scores below zeroshot.

## 6. *explanations*: how good are the explanations?
![Explanation quality](./figures/explanations.png)
gpt-oss solves more (60% vs. 27%). When Qwen does solve, it explains nearly every cell (99.5% vs. 68%), and its steps match its final grid far more often (75% vs. 6%). Written steps are almost all correct for both. The solved-only bars rest on 18 gpt-oss and just 8 Qwen replies, so treat them as indicative.