#!/usr/bin/env python3
"""Lexicographically smallest exact cover, batch solver (optimized).

Lex-min sorted row list == characteristic-vector lex-max (prefer including
the smaller row at the first difference), so rows are decided in ascending
order: include row r iff some exact cover extends the decisions so far + r.

The feasibility oracle is a bitset Algorithm X (MRV column choice) that
returns a *witness* cover (row bitmask), memoised by the set of columns
still to cover.  The memo key needs nothing else: rows usable for a column
set are exactly those whose mask fits inside it (a row disjoint from every
already-covered column), and a row the greedy loop has skipped can never
appear in a later witness -- if it did, that witness plus the rows included
since would have been a cover extending the earlier decision to include it,
contradicting the skip.  So one memo serves every greedy step.

Greedy step for row r: if the current witness already contains r, take it
for free.  Otherwise ask the oracle about the columns left after taking r;
a witness there means r improves the answer lexicographically, so take r
and adopt the new witness.  Each successful oracle call strictly improves
the witness, and failures are memoised, so total search work stays close
to a single feasibility search instead of one per row.

I/O: no argv -> the single /input/*.in file, answer to /output/<id>.out.
With argv: main.py <infile> <outfile> (local testing).  Stdlib only.
"""

import os
import sys

sys.setrecursionlimit(10000)

# Column token -> bit, for bytes-level parsing without int() per token.
_BIT = {str(i).encode(): 1 << i for i in range(30)}


def parse(data):
    """Batch bytes -> list of (C, [row_mask, ...]).  Input format is the
    brief's: LF lines, single spaces, no empty lines (a trailing empty
    piece after the final LF is tolerated)."""
    lines = data.split(b"\n")
    bit = _BIT
    cases = []
    append_case = cases.append
    pos = 0
    while pos < len(lines) and not lines[pos]:
        pos += 1
    if pos >= len(lines):
        return cases
    t = int(lines[pos])
    pos += 1
    for _ in range(t):
        while pos < len(lines) and not lines[pos]:
            pos += 1
        if pos >= len(lines):
            break
        header = lines[pos].split()
        pos += 1
        r_count = int(header[0])
        c_count = int(header[1])
        rows = []
        append_row = rows.append
        for _ in range(r_count):
            mask = 0
            for tok in lines[pos].split():
                mask |= bit[tok]
            pos += 1
            append_row(mask)
        append_case((c_count, rows))
    return cases


def solve_instance(c_count, rows):
    """Sorted row indices of the lex-min exact cover, or None."""
    r_count = len(rows)
    full = (1 << c_count) - 1
    if full == 0:
        return []

    # Column -> bitmask of rows covering it.
    col_rows = [0] * c_count
    for i, m in enumerate(rows):
        bit_i = 1 << i
        while m:
            b = m & -m
            col_rows[b.bit_length() - 1] |= bit_i
            m ^= b
    # Row -> bitmask of rows sharing >= 1 column with it (incl. itself).
    conflict = [None] * r_count

    def conflict_of(r):
        cm = conflict[r]
        if cm is None:
            cm = 0
            m = rows[r]
            while m:
                b = m & -m
                cm |= col_rows[b.bit_length() - 1]
                m ^= b
            conflict[r] = cm
        return cm

    memo = {}          # cols -> witness row bitmask, or -1 if uncoverable
    memo_get = memo.get
    popcount = int.bit_count

    def oracle(cols, avail):
        """Witness cover (row bitmask) of exactly `cols` using rows from
        `avail` (invariant: every avail row's mask fits inside cols),
        or -1 if none exists."""
        if cols == 0:
            return 0
        w = memo_get(cols)
        if w is not None:
            return w
        # MRV: uncovered column with fewest available covering rows.
        best_cand = 0
        best_n = 65
        m = cols
        while m:
            b = m & -m
            cand = col_rows[b.bit_length() - 1] & avail
            n = popcount(cand)
            if n == 0:
                memo[cols] = -1
                return -1
            if n < best_n:
                best_n = n
                best_cand = cand
                if n == 1:
                    break
            m ^= b
        cand = best_cand
        while cand:
            b = cand & -cand
            r = b.bit_length() - 1
            sub = oracle(cols & ~rows[r], avail & ~conflict_of(r))
            if sub >= 0:
                w = sub | b
                memo[cols] = w
                return w
            cand ^= b
        memo[cols] = -1
        return -1

    avail = (1 << r_count) - 1
    witness = oracle(full, avail)
    if witness < 0:
        return None

    included = []
    append_inc = included.append
    cols = full
    for r in range(r_count):
        if cols == 0:
            break
        bit_r = 1 << r
        if witness & bit_r:
            append_inc(r)
            cols &= ~rows[r]
            avail &= ~conflict_of(r)
            witness &= ~bit_r
            continue
        rm = rows[r]
        if rm == 0 or rm & ~cols:
            continue
        w2 = oracle(cols & ~rm, avail & ~conflict_of(r))
        if w2 >= 0:
            append_inc(r)
            cols &= ~rm
            avail &= ~conflict_of(r)
            witness = w2
        else:
            avail &= ~bit_r      # forbid r for later oracle calls
    return included


def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        names = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
        in_path = os.path.join("/input", names[0])
        base = names[0]
        out_id = base[:-3] if base.endswith(".in") else base
        out_path = os.path.join("/output", out_id + ".out")
        os.makedirs("/output", exist_ok=True)
    with open(in_path, "rb") as fh:
        data = fh.read()
    out_lines = []
    append_line = out_lines.append
    for c_count, rows in parse(data):
        sol = solve_instance(c_count, rows)
        if sol is None:
            append_line("-1")
        else:
            append_line(" ".join(map(str, sol)))
    with open(out_path, "w") as fh:
        fh.write("\n".join(out_lines) + "\n")


if __name__ == "__main__":
    main(sys.argv)
