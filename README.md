# makefun-exact-cover-blitz

[![make.fun · u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b](https://make.fun/badge/u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b.svg)](https://make.fun/bounty/u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b)
[![rank](https://make.fun/badge/u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b/cookie1122357/makefun-exact-cover-blitz/rank.svg)](https://make.fun/bounty/u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b)
[![reward](https://make.fun/badge/u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b/cookie1122357/makefun-exact-cover-blitz/reward.svg)](https://make.fun/bounty/u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b)

Fastest 64-board exact-cover solver for the [Exact Cover Blitz](https://make.fun/bounty/u-bryanphan-exact-cover-blitz-fastest-64-board-solver-8304666b) bounty on make.fun (top 5 fastest share $10 + $0.85/entrant).

## What it does

Reads a batch of up to 64 exact-cover instances from `/input/<id>.in` and writes one solution line per instance to `/output/<id>.out`: the lexicographically smallest sorted space-separated row indices covering every column exactly once, or `-1` if no exact cover exists.

## Method

Lexicographic order on sorted row lists is the same as lexicographic order on characteristic vectors read row 0..R-1 with 1 > 0, so the lexicographically smallest cover is the characteristic-vector lex-maximum cover, found greedily row by row: include row r iff some exact cover extends the decisions made so far plus r.

Each "is there a cover?" question is answered by a bitset Algorithm X feasibility search (MRV column choice via 8-bit chunk tables, rows tried ascending, first hit wins) returning a witness cover memoised by the set of columns still to cover, shared across all greedy steps of one instance. The column-to-rows transpose is a 64x64 SWAR bit-matrix transpose packed with `struct`.

`main.py` is a startup stub: on CPython 3.13 it execs a marshal bytecode blob compiled from the solver source (skipping parse/compile time at startup); the identical source is embedded in the stub as a fallback for other interpreters and shipped readably as `exact_cover_source.py`. Input parsing splits the batch with `splitlines`, and the stage masks are built from a byte-pattern formula instead of a table loop, trimming fixed per-file startup work.

Pure Python 3 standard library, no network, no extra files. Garbage collection is disabled in the stub, since the solver's allocations are short-lived and acyclic.

## Local check

```sh
python3 main.py examples/input.in examples/output.out
```

Or with the kit's public examples:

```sh
python3 main.py < sample.txt
```

Sample from the bounty description (`sample.txt`):

```text
2
6 7
0 3 6
0 3
3 4 6
2 4 5
1 2 5 6
1 6
3 3
0 1
1 2
0 2
```

Expected output:

```text
1 3 5
-1
```
