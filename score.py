"""
Parse a 9x9 grid out of a model reply and score it like the paper's Table 1.
Basically, a score how it did; we get accuracy for the whole thing, row, and col 

Metrics (per puzzle):
  parse_ok         a 9x9 grid was found (False = no answer, e.g. the model gave up)
  complete         that grid has no 0s left (an unfinished grid still gets
                   partial credit: each 0 counts as a wrong cell)
  givens_kept      model didn't change any pre-filled cell
  cell_acc         fraction of the *blank* cells filled correctly (App. C:
                   givens aren't counted, or every model would get free points)
  row_acc /
  col_acc /
  box_acc          fraction of the 9 rows / cols / boxes that exactly match
                   the solution (unique solution => matching == correct)
  full_correct     whole grid matches
  valid_grid       grid obeys all rules (should equal full_correct when the
                   givens are kept, since the puzzles are unique; a mismatch
                   means the model changed givens to make it "work")

An unparseable reply scores 0 on everything (counted as wrong, like a human
grader would), and parse_ok lets you report how often that happened.
"""
import re

ROW_PREFIX = re.compile(r"^\s*(row\s*\d+|r\d+)\s*[:.)\-]?\s*", re.I)
THINK = re.compile(r"<think>.*?</think>", re.S | re.I)


def _line_digits(line):
    line = ROW_PREFIX.sub("", line)   # "Row 3: 4 5 ..." -> "4 5 ..."
    digits = re.findall(r"\d", line)
    if len(digits) == 9 and not re.search(r"\d\d", re.sub(r"[\s,|\[\]]", " ", line)):
        return [int(d) for d in digits]
    if len(digits) == 9 and re.fullmatch(r"[\s\d|,\[\]\-+.]*", line):
        return [int(d) for d in digits]   # "534678912" style
    return None


def parse_grid(text):
    """Return the LAST 9x9 grid in the reply (the final answer), or None."""
    if not text:
        return None
    text = THINK.sub("", text)
    if re.search(r"</think>", text, re.I):     # thinking left in the reply without an
        text = re.split(r"</think>", text, flags=re.I)[-1]   # opening tag: keep the answer part
    rows, best, partial = [], None, None
    for line in text.splitlines():
        d = _line_digits(line)
        if d is not None:
            rows.append(d)
            if len(rows) >= 9:
                if all(x for r in rows[-9:] for x in r):
                    best = rows[-9:]      # last complete grid
                else:
                    partial = rows[-9:]   # last grid with some 0s left
        elif line.strip() and not re.fullmatch(r"[\s\-+|=_`]*", line):
            rows = []   # non-grid text breaks the run; separator lines don't
    if best is None:
        # fallback: grid given as one blob, e.g. [[5,3,...],[...]] on one line
        tail = re.findall(r"\d", text[-600:])
        if len(tail) >= 81:
            flat = [int(d) for d in tail[-81:]]
            best = [flat[i * 9:(i + 1) * 9] for i in range(9)]
    if best is not None and all(x for r in best for x in r):
        return best
    return partial   # fallback: unfinished grid (0s are scored as wrong cells), or None


def _units():
    rows = [[(r, c) for c in range(9)] for r in range(9)]
    cols = [[(r, c) for r in range(9)] for c in range(9)]
    boxes = [[(br * 3 + i, bc * 3 + j) for i in range(3) for j in range(3)]
             for br in range(3) for bc in range(3)]
    return rows, cols, boxes


ROWS, COLS, BOXES = _units()


def score(puzzle, solution, reply):
    g = parse_grid(reply)
    out = {"parse_ok": g is not None,
           "complete": g is not None and all(x for r in g for x in r)}
    if g is None:
        out.update(givens_kept=False, cell_acc=0.0, row_acc=0.0, col_acc=0.0,
                   box_acc=0.0, full_correct=False, valid_grid=False)
        return out
    blanks = [(r, c) for r in range(9) for c in range(9) if puzzle[r][c] == 0]
    unit_acc = lambda units: sum(all(g[r][c] == solution[r][c] for r, c in u)
                                 for u in units) / 9
    out.update(
        givens_kept=all(g[r][c] == puzzle[r][c] for r in range(9) for c in range(9)
                        if puzzle[r][c]),
        cell_acc=sum(g[r][c] == solution[r][c] for r, c in blanks) / len(blanks),
        row_acc=unit_acc(ROWS), col_acc=unit_acc(COLS), box_acc=unit_acc(BOXES),
        full_correct=g == solution,
        valid_grid=all(sorted(g[r][c] for r, c in u) == list(range(1, 10))
                       for u in ROWS + COLS + BOXES),
    )
    return out


def constraint_check(grid, puzzle):
    """Which rules does a grid satisfy, regardless of the true solution?
    Used per turn in the staged method: after the row turn, are rows valid? etc."""
    if grid is None:
        return {"parse_ok": False, "givens_kept": False,
                "rows_valid": 0.0, "cols_valid": 0.0, "boxes_valid": 0.0}
    ok = lambda units: sum(sorted(grid[r][c] for r, c in u) == list(range(1, 10))
                           for u in units) / 9
    return {"parse_ok": True,
            "givens_kept": all(grid[r][c] == puzzle[r][c] for r in range(9)
                               for c in range(9) if puzzle[r][c]),
            "rows_valid": ok(ROWS), "cols_valid": ok(COLS), "boxes_valid": ok(BOXES)}