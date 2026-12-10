#!/usr/bin/env python3
"""Exact Cover Blitz solver: lexicographically smallest exact cover.

Method
------
Lexicographic order on sorted row lists is the same as lexicographic order
on characteristic vectors read row 0..R-1 with 1 > 0: two covers first
differ (in sorted order) at the smallest row index where their membership
differs, and the cover containing that row is the smaller one.  Hence the
lexicographically smallest cover is the characteristic-vector lex-maximum
cover, found greedily row by row: include row r iff some exact cover
extends the decisions made so far plus r.

Each "is there a cover?" question is answered by a bitset Algorithm X
feasibility search (MRV column choice, rows tried ascending, first hit
wins) with a shared failure memo keyed by (remaining columns, available
rows).  The memo is shared across all greedy steps of one instance, so
work done proving one branch dead is never repeated.

Why plain first-found Algorithm X is NOT enough: branching on "which row
covers column c" partitions solutions by that row, and a later branch can
contain a smaller row that does not cover c, e.g. covers {5,7,8} vs
{0,6} -- first-found returns {5,7,8} although {0,6} is smaller.  The
greedy loop above is what makes the result provably lex-minimal.

I/O contract (RULES): no argv -> read the single file in /input, write
/output/<id>.out.  With argv: main.py <infile> <outfile> (local testing).
Pure Python 3 standard library.  No stdin/stdout use.
"""

import os
import sys

sys.setrecursionlimit(10000)


def parse(data):
    """Parse batch bytes -> list of (C, [row_mask, ...])."""
    lines = data.split(b"\n")
    pos = 0
    n = len(lines)

    def next_nonempty():
        nonlocal pos
        while pos < n and not lines[pos].strip():
            pos += 1
        if pos >= n:
            return None
        line = lines[pos]
        pos += 1
        return line

    first = next_nonempty()
    if first is None:
        return []
    t = int(first.split()[0])
    cases = []
    for _ in range(t):
        header = next_nonempty()
        if header is None:
            break
        parts = header.split()
        r, c = int(parts[0]), int(parts[1])
        rows = []
        for _ in range(r):
            line = lines[pos] if pos < n else b""
            pos += 1
            mask = 0
            for tok in line.split():
                mask |= 1 << int(tok)
            rows.append(mask)
        cases.append((c, rows))
    return cases


def solve_instance(c, rows):
    """Return sorted list of row indices of the lex-min exact cover, or None."""
    r_count = len(rows)
    full = (1 << c) - 1
    if c == 0:
        return []
    # Column -> bitmask of rows covering it.
    col_rows = [0] * c
    for i, m in enumerate(rows):
        mm = m
        while mm:
            b = mm & -mm
            col_rows[b.bit_length() - 1] |= 1 << i
            mm ^= b
    # Row -> bitmask of rows sharing >= 1 column with it (incl. itself).
    conflict = [0] * r_count
    for i in range(r_count):
        cm = 0
        mm = rows[i]
        while mm:
            b = mm & -mm
            cm |= col_rows[b.bit_length() - 1]
            mm ^= b
        conflict[i] = cm

    failed = set()
    bit_count = int.bit_count

    def feasible(cols, avail):
        """True iff the uncovered columns `cols` can be exactly covered
        using only rows in `avail` (every avail row's mask is a subset
        of `cols`).  First hit wins; failures are memoised."""
        if cols == 0:
            return True
        key = cols | (avail << 30)
        if key in failed:
            return False
        # MRV: uncovered column with fewest available covering rows.
        best_rows = 0
        best_n = 1 << 30
        m = cols
        while m:
            b = m & -m
            cand = col_rows[b.bit_length() - 1] & avail
            nn = bit_count(cand)
            if nn == 0:
                failed.add(key)
                return False
            if nn < best_n:
                best_n = nn
                best_rows = cand
                if nn == 1:
                    break
            m ^= b
        cand = best_rows
        while cand:
            b = cand & -cand
            rr = b.bit_length() - 1
            if feasible(cols & ~rows[rr], avail & ~conflict[rr]):
                return True
            cand ^= b
        failed.add(key)
        return False

    all_rows = (1 << r_count) - 1
    if not feasible(full, all_rows):
        return None

    included = []
    cols = full
    forbidden = 0  # rows decided out
    for r in range(r_count):
        if cols == 0:
            break
        rm = rows[r]
        if rm == 0:
            continue
        if rm & ~cols:
            continue  # conflicts with an included row
        if (forbidden >> r) & 1:
            continue
        # Available rows: mask subset of remaining cols, not forbidden.
        avail = 0
        for i in range(r_count):
            if not (forbidden >> i) & 1 and not (rows[i] & ~cols):
                avail |= 1 << i
        # Forced? r is the only available row covering some remaining col.
        forced = False
        mm = rm
        while mm:
            b = mm & -mm
            if bit_count(col_rows[b.bit_length() - 1] & avail) == 1:
                forced = True
                break
            mm ^= b
        if not forced:
            new_cols = cols & ~rm
            new_avail = avail & ~conflict[r]
            if not feasible(new_cols, new_avail):
                forbidden |= 1 << r
                continue
        included.append(r)
        cols &= ~rm
    if cols != 0:
        return None  # unreachable: feasibility invariant is maintained
    return included


def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        in_dir = "/input"
        names = sorted(
            f for f in os.listdir(in_dir) if f.endswith(".in")
        )
        in_path = os.path.join(in_dir, names[0])
        base = os.path.basename(names[0])
        out_id = base[:-3] if base.endswith(".in") else base
        out_path = os.path.join("/output", out_id + ".out")
        os.makedirs("/output", exist_ok=True)
    with open(in_path, "rb") as fh:
        data = fh.read()
    out_lines = []
    for c, rows in parse(data):
        sol = solve_instance(c, rows)
        if sol is None:
            out_lines.append("-1")
        else:
            out_lines.append(" ".join(str(x) for x in sol))
    with open(out_path, "w") as fh:
        fh.write("\n".join(out_lines) + "\n")


if __name__ == "__main__":
    main(sys.argv)
