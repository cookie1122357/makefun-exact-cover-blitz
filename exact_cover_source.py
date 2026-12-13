#!/usr/bin/env python3
# Readable source for the solver shipped in main.py.
# main.py is a small startup stub: on CPython 3.13 it execs a marshal
# bytecode blob (_B) compiled from exactly this source (skipping parse /
# compile time at startup), and it embeds this same source text as _S.
# Fallback: if the interpreter is not 3.13, or loading the bytecode blob
# raises, the stub falls back to exec(compile(_S, 'main.py', 'exec')).
# So behaviour is identical either way; only startup cost differs.
# This file is the human-readable copy of _S for review and audit.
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
contradicting the skip.  So one memo serves every greedy step.  Forced
(unit-column) rows are applied in-frame in a chain; recursion only happens
at branching nodes.  The MRV scan iterates the uncovered columns in
ascending order via 6-bit chunk tables (same order/decisions as bit
iteration, cheaper per column).

Greedy step for row r: if the current witness already contains r, take it
for free.  Otherwise ask the oracle about the columns left after taking r;
a witness there means r improves the answer lexicographically, so take r
and adopt the new witness.  Each successful oracle call strictly improves
the witness, and failures are memoised, so total search work stays close
to a single feasibility search instead of one per row.

Parsing builds only row masks token by token; the column->rows index is
then produced by a SWAR 64x64 bit-matrix transpose of the packed row
masks (small instances use a plain loop instead).

I/O: no argv -> the single /input/*.in file, answer to /output/<id>.out.
With argv: main.py <infile> <outfile> (local testing).  Stdlib only.
"""

import array
import os
import sys

sys.setrecursionlimit(10000)


def _chunk_tables():
    ch = [(), (0,)]
    for c in range(1, 6):
        ch += [t + (c,) for t in ch]
    return [ch] + [[tuple(x + off for x in t) for t in ch]
                   for off in (6, 12, 18, 24)]


_CH0, _CH1, _CH2, _CH3, _CH4 = _chunk_tables()

# Column token -> bit, for bytes-level parsing without int() per token.
_BIT = {str(i).encode(): 1 << i for i in range(30)}


# SWAR 64x64 bit-matrix transpose stages: (mask, shift) for block sizes
# 32,16,8,4,2,1.  Row masks are packed at 64-bit stride; after the stages
# column c's row-bitmask sits at bits [64c, 64c+64).  Masks are built by
# formula at import (a few big-int ops), not stored as tables.
def _stage_mask(j):
    unit = ((1 << j) - 1) << j
    cols_pat = unit * (((1 << 64) - 1) // ((1 << (2 * j)) - 1)) if j < 32 else unit
    unit_r = ((1 << (64 * j)) - 1) // ((1 << 64) - 1)
    rows_pat = unit_r * (((1 << 4096) - 1) // ((1 << (128 * j)) - 1)) if j < 32 else unit_r
    return cols_pat * rows_pat


_STAGES = [(_stage_mask(j), 64 * j - j) for j in (32, 16, 8, 4, 2, 1)]
_SWAR_OK = array.array("Q").itemsize == 8 and sys.byteorder == "little"


def _col_rows_swar(c_count, rows):
    buf = array.array("Q", rows + [0] * (64 - len(rows)))
    x = int.from_bytes(buf.tobytes(), "little")
    for mask, shift in _STAGES:
        t = ((x >> shift) ^ x) & mask
        x ^= t ^ (t << shift)
    out = array.array("Q")
    out.frombytes(x.to_bytes(256, "little"))
    return list(out)[:c_count]


def _col_rows_loop(c_count, rows):
    col_rows = [0] * c_count
    for i, m in enumerate(rows):
        bit_i = 1 << i
        while m:
            b = m & -m
            col_rows[b.bit_length() - 1] |= bit_i
            m ^= b
    return col_rows


def parse(data):
    lines = data.split(b"\n")
    if not lines[0]:
        lines = [l for l in lines if l]
    bit = _BIT
    col_rows_of = _col_rows_swar if _SWAR_OK else _col_rows_loop
    cases = []
    append_case = cases.append
    t = int(lines[0])
    pos = 1
    for _ in range(t):
        header = lines[pos].split()
        pos += 1
        r_count = int(header[0])
        c_count = int(header[1])
        rows = []
        append_row = rows.append
        for i in range(r_count):
            mask = 0
            for tok in lines[pos].split():
                mask |= bit[tok]
            pos += 1
            append_row(mask)
        append_case((c_count, rows,
                     col_rows_of(c_count, rows) if r_count > 12
                     else _col_rows_loop(c_count, rows)))
    return cases


def solve_instance(c_count, rows, col_rows=None):
    """Sorted row indices of the lex-min exact cover, or None."""
    r_count = len(rows)
    full = (1 << c_count) - 1
    if full == 0:
        return []

    if col_rows is None:
        col_rows = _col_rows_loop(c_count, rows)
    # Row -> bitmask of rows sharing >= 1 column with it (incl. itself),
    # built lazily per row.
    all_rows = (1 << r_count) - 1
    not_conflict = [None] * r_count
    not_rows = [~m for m in rows]
    ch0, ch1, ch2, ch3, ch4 = _CH0, _CH1, _CH2, _CH3, _CH4

    def not_conflict_of(r):
        cm = not_conflict[r]
        if cm is None:
            cm = 0
            m = rows[r]
            while m:
                b = m & -m
                cm |= col_rows[b.bit_length() - 1]
                m ^= b
            cm = all_rows & ~cm
            not_conflict[r] = cm
        return cm

    memo = {}          # cols -> witness row bitmask, or -1 if uncoverable
    memo_get = memo.get
    popcount = int.bit_count

    def oracle(cols, avail):
        """Witness cover of exactly `cols` from `avail`, or -1.
        Memo is keyed by the entry `cols` only; intermediate forced
        states are not memoised."""
        if cols == 0:
            return 0
        w = memo_get(cols)
        if w is not None:
            return w
        orig_cols = cols
        forced = 0
        while True:
            # MRV: uncovered column with fewest available covering rows,
            # scanned in ascending column order via 6-bit chunk tables.
            best_cand = 0
            best_n = 65
            for c in ch0[cols & 63]:
                cand = col_rows[c] & avail
                n = popcount(cand)
                if n == 0:
                    memo[orig_cols] = -1
                    return -1
                if n < best_n:
                    best_n = n
                    best_cand = cand
                    if n == 1:
                        break
            if best_n != 1:
                for c in ch1[(cols >> 6) & 63]:
                    cand = col_rows[c] & avail
                    n = popcount(cand)
                    if n == 0:
                        memo[orig_cols] = -1
                        return -1
                    if n < best_n:
                        best_n = n
                        best_cand = cand
                        if n == 1:
                            break
                if best_n != 1:
                    for c in ch2[(cols >> 12) & 63]:
                        cand = col_rows[c] & avail
                        n = popcount(cand)
                        if n == 0:
                            memo[orig_cols] = -1
                            return -1
                        if n < best_n:
                            best_n = n
                            best_cand = cand
                            if n == 1:
                                break
                    if best_n != 1:
                        for c in ch3[(cols >> 18) & 63]:
                            cand = col_rows[c] & avail
                            n = popcount(cand)
                            if n == 0:
                                memo[orig_cols] = -1
                                return -1
                            if n < best_n:
                                best_n = n
                                best_cand = cand
                                if n == 1:
                                    break
                        if best_n != 1:
                            for c in ch4[cols >> 24]:
                                cand = col_rows[c] & avail
                                n = popcount(cand)
                                if n == 0:
                                    memo[orig_cols] = -1
                                    return -1
                                if n < best_n:
                                    best_n = n
                                    best_cand = cand
                                    if n == 1:
                                        break
            if best_n != 1:
                break
            r = best_cand.bit_length() - 1
            forced |= best_cand
            cols &= not_rows[r]
            if cols == 0:
                memo[orig_cols] = forced
                return forced
            nc = not_conflict[r]
            avail &= nc if nc is not None else not_conflict_of(r)
        cand = best_cand
        while cand:
            b = cand & -cand
            r = b.bit_length() - 1
            nc = not_conflict[r]
            sub = oracle(cols & not_rows[r],
                         avail & (nc if nc is not None else not_conflict_of(r)))
            if sub >= 0:
                w = forced | sub | b
                memo[orig_cols] = w
                return w
            cand ^= b
        memo[orig_cols] = -1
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
            nc = not_conflict[r]
            avail &= nc if nc is not None else not_conflict_of(r)
            witness &= ~bit_r
            continue
        rm = rows[r]
        if rm == 0 or rm & ~cols:
            continue
        nc = not_conflict[r]
        if nc is None:
            nc = not_conflict_of(r)
        w2 = oracle(cols & ~rm, avail & nc)
        if w2 >= 0:
            append_inc(r)
            cols &= ~rm
            avail &= nc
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
    for case in parse(data):
        sol = solve_instance(*case)
        if sol is None:
            append_line("-1")
        else:
            append_line(" ".join(map(str, sol)))
    fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.write(fd, ("\n".join(out_lines) + "\n").encode())
    os.close(fd)


if __name__ == "__main__":
    main(sys.argv)
    os._exit(0)
