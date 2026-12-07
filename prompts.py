"""
Prompts for every LLM method.

  zeroshot  (method 1)  paper's App. B prompt, 6x6 -> 9x9. Natural language only.
  logic     (method 2)  same task + the full HW3 encoding as logic formulas, all at
                        once (NLI-style: natural language AND logic format).
  staged    (method 4)  same rules + formulas as `logic`, but given one constraint
                        family per turn, in the order of sudoku.py's encode_rules():
                        cell -> rows -> columns -> boxes. The model updates its grid
                        every turn. (Givens come in turn 1, since there's nothing to
                        update without the puzzle; in encode_puzzle they come last.)
  logic_multi (control) `logic` prompt in turn 1, then 3 turns of "check and fix".
  zeroshot_multi        `zeroshot` prompt in turn 1, then 3 turns of "check and fix" (no formulas).
  logic_only            rules given ONLY as formulas, no natural-language rule sentences, 1 turn.
                        Same number of turns as `staged`, without the gradual rules.
  explain               step-by-step explanation in a fixed, machine-checkable format.

`logic` vs `staged` carry the same content, so comparing them isolates the effect of
introducing constraints gradually.

Notation in the prompts: x[i][j][k] is true iff the cell in row i, column j holds
digit k, with i, j, k in 1..9 (sudoku.py uses 0-indexed k, i.e. value k+1).
"""

# ---------------------------------------------------------------- shared pieces
RULES_NL = """Row Constraint: Each number from 1 to 9 must appear exactly once in every row.
Column Constraint: Each number from 1 to 9 must appear exactly once in every column.
Box Constraint: Each number from 1 to 9 must appear exactly once in each of the nine 3×3 boxes."""

INPUT_FORMAT = """Input Format: A 9×9 grid is represented by nine lines of input. Each line contains nine space-separated integers. The number 0 indicates an empty cell that you need to fill, while numbers 1 to 9 represent pre-filled cells."""

OUTPUT_ONLY = "Provide the completed 9×9 grid only, as nine lines of nine space-separated integers."

VARIABLES = """Variables: x[i][j][k] is true if and only if the cell in row i, column j contains the digit k (i, j, k ∈ {1,…,9}). Boxes are numbered b ∈ {1,…,9} left to right, top to bottom; cells(b) is the set of 9 cells in box b."""

# One entry per block of encode_rules(): (name, natural language, formula)
CONSTRAINTS = [
    ("Cell",
     "Every cell contains exactly one number from 1 to 9.",
     "∀i,j: (x[i][j][1] ∨ x[i][j][2] ∨ … ∨ x[i][j][9])\n"
     "∀i,j, ∀k≠k': ¬(x[i][j][k] ∧ x[i][j][k'])"),
    ("Row",
     "Each number from 1 to 9 appears exactly once in every row.",
     "∀i,k: (x[i][1][k] ∨ x[i][2][k] ∨ … ∨ x[i][9][k])\n"
     "∀i,k, ∀j≠j': ¬(x[i][j][k] ∧ x[i][j'][k])"),
    ("Column",
     "Each number from 1 to 9 appears exactly once in every column.",
     "∀j,k: (x[1][j][k] ∨ x[2][j][k] ∨ … ∨ x[9][j][k])\n"
     "∀j,k, ∀i≠i': ¬(x[i][j][k] ∧ x[i'][j][k])"),
    ("Box",
     "Each number from 1 to 9 appears exactly once in each of the nine 3×3 boxes.",
     "∀b,k: ⋁_{(i,j)∈cells(b)} x[i][j][k]\n"
     "∀b,k, ∀(i,j)≠(i',j') ∈ cells(b): ¬(x[i][j][k] ∧ x[i'][j'][k])"),
]


def grid_text(puzzle):
    return "\n".join(" ".join(str(x) for x in row) for row in puzzle)


def givens_formula(puzzle):
    lits = [f"x[{i+1}][{j+1}][{v}]" for i, row in enumerate(puzzle)
            for j, v in enumerate(row) if v]
    return " ∧ ".join(lits)


def constraint_block(n, name, nl, formula):
    return f"Constraint {n} ({name}): {nl}\nFormula:\n{formula}"


# ---------------------------------------------------------------- method 1
ZEROSHOT = """Task Description: You are given an incomplete 9×9 Sudoku grid. The objective is to fill in the empty cells (represented by 0s) with numbers from 1 to 9 while following these rules:
{rules}
Important: Do not use any code to solve this puzzle. Solve this puzzle using logical reasoning and only provide the final grid.
{input_format}
Output Format: Output the completed 9×9 grid, replacing the 0s with the correct numbers from 1 to 9, such that all the constraints are satisfied.
Problem to Solve:
{grid}
Provide the completed 9×9 grid only"""


def zeroshot(puzzle):
    return ZEROSHOT.format(rules=RULES_NL, input_format=INPUT_FORMAT, grid=grid_text(puzzle))


# ---------------------------------------------------------------- method 2
LOGIC = """Task Description: You are given an incomplete 9×9 Sudoku grid. The objective is to fill in the empty cells (represented by 0s) with numbers from 1 to 9. The rules are given below both in natural language and as propositional logic formulas; a solution is an assignment that makes every formula true.
Important: Do not use any code to solve this puzzle. Solve this puzzle using logical reasoning and only provide the final grid.

{variables}

{constraints}

Constraint 5 (Givens): The pre-filled cells keep their values.
Formula:
{givens}

{input_format}
Problem to Solve:
{grid}
{output_only}"""


def logic(puzzle):
    blocks = "\n\n".join(constraint_block(n + 1, *c) for n, c in enumerate(CONSTRAINTS))
    return LOGIC.format(variables=VARIABLES, constraints=blocks, givens=givens_formula(puzzle),
                        input_format=INPUT_FORMAT, grid=grid_text(puzzle),
                        output_only=OUTPUT_ONLY)


# ---------------------------------------------------------------- method 4
STAGED_FIRST = """Task Description: We will build a solution to a 9×9 grid puzzle step by step. In each step I will add one new logical constraint, given both in natural language and as a propositional logic formula. After each step, output a 9×9 grid (digits 1 to 9, no 0s) that satisfies ALL constraints given so far. Later steps add more constraints, so you may need to change your grid.
Important: Do not use any code. Use logical reasoning and only provide the grid.

{variables}

{input_format}
Puzzle:
{grid}

Constraint 0 (Givens): The pre-filled cells keep their values.
Formula:
{givens}

{first}

Output a 9×9 grid that satisfies Constraints 0 and 1, as nine lines of nine space-separated integers. Provide the grid only."""

STAGED_NEXT = """New constraint added:

{block}

Update your grid so that it satisfies Constraints 0 through {n}. Provide the updated 9×9 grid only, as nine lines of nine space-separated integers."""

STAGED_LAST_SUFFIX = "\nThis is the final constraint, so this grid is your final answer."


def staged(puzzle):
    """List of user messages, one per turn (sent in order, with replies in between)."""
    first = constraint_block(1, *CONSTRAINTS[0])
    turns = [STAGED_FIRST.format(variables=VARIABLES, input_format=INPUT_FORMAT,
                                 grid=grid_text(puzzle), givens=givens_formula(puzzle),
                                 first=first)]
    for n, c in enumerate(CONSTRAINTS[1:], start=2):
        msg = STAGED_NEXT.format(block=constraint_block(n, *c), n=n)
        if n == len(CONSTRAINTS):
            msg += STAGED_LAST_SUFFIX
        turns.append(msg)
    return turns


# ---------------------------------------------------------------- control for method 4
# Same total content and number of turns as `staged`, but every constraint is given
# up front (the `logic` prompt) and turns 2-4 only ask the model to check and fix.
# staged vs logic_multi isolates the gradual introduction from "more turns/attempts".
CHECK_NEXT = """Check your grid against all of Constraints 1 through 5 above. If any constraint is violated, fix the grid. Provide the 9×9 grid only, as nine lines of nine space-separated integers."""


def logic_multi(puzzle):
    msgs = [logic(puzzle)] + [CHECK_NEXT] * 3
    msgs[-1] += "\nThis is the final check, so this grid is your final answer."
    return msgs


# ---------------------------------------------------------------- more controls
# zeroshot_multi: the plain-English zeroshot prompt, then 3x "check and fix" (no formulas).
#   logic_multi vs zeroshot_multi isolates the formulas in the multi-turn setting.
CHECK_NL = """Check your grid against the rules above: each number from 1 to 9 exactly once in every row, every column, and every 3×3 box, and the pre-filled cells unchanged. If any rule is violated, fix the grid. Provide the 9×9 grid only, as nine lines of nine space-separated integers."""


def zeroshot_multi(puzzle):
    msgs = [zeroshot(puzzle)] + [CHECK_NL] * 3
    msgs[-1] += "\nThis is the final check, so this grid is your final answer."
    return msgs


# logic_only: the rules ONLY as formulas (no natural-language rule sentences), 1 turn.
#   logic_only vs logic isolates the natural-language rules; vs zeroshot, the format.
LOGIC_ONLY = """Task Description: You are given an incomplete 9×9 grid puzzle. Fill in the empty cells (represented by 0s) with numbers from 1 to 9 so that every formula below is true.
Important: Do not use any code to solve this puzzle. Solve this puzzle using logical reasoning and only provide the final grid.

{variables}

{constraints}

{input_format}
Problem to Solve:
{grid}
{output_only}"""


def logic_only(puzzle):
    blocks = [f"Constraint {n + 1}:\n{formula}" for n, (_, _, formula) in enumerate(CONSTRAINTS)]
    blocks.append(f"Constraint {len(CONSTRAINTS) + 1}:\n{givens_formula(puzzle)}")
    return LOGIC_ONLY.format(variables=VARIABLES, constraints="\n\n".join(blocks),
                             input_format=INPUT_FORMAT, grid=grid_text(puzzle),
                             output_only=OUTPUT_ONLY)


# ---------------------------------------------------------------- explanations
EXPLAIN = """Task Description: You are given an incomplete 9×9 Sudoku grid. The objective is to fill in the empty cells (represented by 0s) with numbers from 1 to 9 while following these rules:
{rules}
Important: Do not use any code to solve this puzzle. Solve this puzzle using logical reasoning.
{input_format}
Problem to Solve:
{grid}
Explain how you solve the puzzle so that a person learning Sudoku could follow along. Write one line per placed digit, in the order you place them, in exactly this format:
r<row>c<col> = <digit> : <why it must go there>
Rows and columns are numbered 1 to 9 from the top-left. After the steps, write FINAL GRID on its own line and then the completed grid as nine lines of nine space-separated integers."""


def explain(puzzle):
    return EXPLAIN.format(rules=RULES_NL, input_format=INPUT_FORMAT, grid=grid_text(puzzle))


SINGLE_TURN = {"zeroshot": zeroshot, "logic": logic, "logic_only": logic_only, "explain": explain}
MULTI_TURN = {"staged": staged, "logic_multi": logic_multi, "zeroshot_multi": zeroshot_multi}