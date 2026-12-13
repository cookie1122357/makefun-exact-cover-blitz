# Lexicographically smallest exact cover, batch solver (round6).
# Lex-min sorted row list == characteristic-vector lex-max, so rows are
# decided ascending: include row r iff some exact cover extends the
# decisions so far + r. Feasibility oracle: bitset Algorithm X, MRV column
# choice via 8-bit chunk tables, witness row bitmask memoised by the set
# of columns still to cover (shared across greedy steps). Column->rows
# transpose via 64x64 SWAR bit-matrix stages packed with struct.
# main.py is a startup stub: on CPython 3.13 it execs a marshal bytecode
# blob compiled from exactly this source and embeds this source as _S;
# on other interpreters, or if blob loading fails, it compiles _S.
# This file is the identical human-readable copy of _S for review.
import os
import struct
import sys
def ct():
    ch = [b'', b'\x00']
    for c in range(1, 8):
        bc = bytes((c,))
        ch += [t + bc for t in ch]
    out = [ch]
    for off in (8, 16):
        tr = bytes((i + off) & 255 for i in range(256))
        out.append([t.translate(tr) for t in ch])
    tr = bytes((i + 24) & 255 for i in range(256))
    out.append([t.translate(tr) for t in ch[:64]])
    return out
_CH0, _CH1, _CH2, _CH3 = ct()
_BIT = {str(i).encode(): 1 << i for i in range(30)}
def _stages():
    out = []
    for j, v in ((1, 0xAA), (2, 0xCC), (4, 0xF0)):
        p = 16 * j
        unit = bytes((v,)) * (p // 2) + bytes(p // 2)
        out.append((int.from_bytes(unit * (512 // p), "little"), 64 * j - j))
    for j in (8, 16, 32):
        w = j // 8
        pat = (bytes(w) + b"\xff" * w) * 32
        unit = pat + bytes(len(pat))
        out.append((int.from_bytes(unit * (512 // len(unit)), "little"), 64 * j - j))
    out.reverse()
    return out
_STAGES = _stages()
_SWAR_OK = sys.byteorder == "little"
_PACK64 = struct.Struct("<64Q").pack
_UNPACK64 = struct.Struct("<32Q").unpack
def crs(cc, rw):
    x = int.from_bytes(_PACK64(*(rw + [0] * (64 - len(rw)))), "little")
    for mk, sh in _STAGES:
        t = ((x >> sh) ^ x) & mk
        x ^= t ^ (t << sh)
    return list(_UNPACK64(x.to_bytes(256, "little")))[:cc]
def crl(cc, rw):
    cr = [0] * cc
    for i, m in enumerate(rw):
        bit_i = 1 << i
        while m:
            b = m & -m
            cr[b.bit_length() - 1] |= bit_i
            m ^= b
    return cr
def parse(data):
    lines = data.splitlines()
    if not lines[0]:
        lines = [l for l in lines if l]
    bit = _BIT
    cro = crs if _SWAR_OK else crl
    cases = []
    ac = cases.append
    it = iter(lines)
    t = int(next(it))
    for _ in range(t):
        hd = next(it).split()
        rc = int(hd[0])
        cc = int(hd[1])
        rw = []
        ar = rw.append
        for i in range(rc):
            mk = 0
            for tok in next(it).split():
                mk |= bit[tok]
            ar(mk)
        ac((cc, rw,
                     cro(cc, rw) if rc > 12
                     else crl(cc, rw)))
    return cases
def solve_instance(cc, rw, cr=None):
    rc = len(rw)
    full = (1 << cc) - 1
    if full == 0:
        return []
    if cr is None:
        cr = crl(cc, rw)
    alr = (1 << rc) - 1
    nc_ = [None] * rc
    nr = [~m for m in rw]
    ch0, ch1, ch2, ch3 = _CH0, _CH1, _CH2, _CH3
    def nco(r):
        cm = nc_[r]
        if cm is None:
            cm = 0
            m = rw[r]
            while m:
                b = m & -m
                cm |= cr[b.bit_length() - 1]
                m ^= b
            cm = alr & ~cm
            nc_[r] = cm
        return cm
    memo = {}          # cl -> wit row bitmask, or -1 if uncoverable
    mg = memo.get
    pc = int.bit_count
    def orc(cl, av):
        if cl == 0:
            return 0
        w = mg(cl)
        if w is not None:
            return w
        oc = cl
        fo = 0
        while True:
            bc = 0
            bn = 65
            for c in ch0[cl & 255]:
                cand = cr[c] & av
                n = pc(cand)
                if n == 0:
                    memo[oc] = -1
                    return -1
                if n < bn:
                    bn = n
                    bc = cand
                    if n == 1:
                        break
            if bn != 1:
                for c in ch1[(cl >> 8) & 255]:
                    cand = cr[c] & av
                    n = pc(cand)
                    if n == 0:
                        memo[oc] = -1
                        return -1
                    if n < bn:
                        bn = n
                        bc = cand
                        if n == 1:
                            break
                if bn != 1:
                    for c in ch2[(cl >> 16) & 255]:
                        cand = cr[c] & av
                        n = pc(cand)
                        if n == 0:
                            memo[oc] = -1
                            return -1
                        if n < bn:
                            bn = n
                            bc = cand
                            if n == 1:
                                break
                    if bn != 1:
                        for c in ch3[cl >> 24]:
                            cand = cr[c] & av
                            n = pc(cand)
                            if n == 0:
                                memo[oc] = -1
                                return -1
                            if n < bn:
                                bn = n
                                bc = cand
                                if n == 1:
                                    break
            if bn != 1:
                break
            r = bc.bit_length() - 1
            fo |= bc
            cl &= nr[r]
            if cl == 0:
                memo[oc] = fo
                return fo
            nc = nc_[r]
            av &= nc if nc is not None else nco(r)
        cand = bc
        while cand:
            b = cand & -cand
            r = b.bit_length() - 1
            nc = nc_[r]
            sub = orc(cl & nr[r],
                         av & (nc if nc is not None else nco(r)))
            if sub >= 0:
                w = fo | sub | b
                memo[oc] = w
                return w
            cand ^= b
        memo[oc] = -1
        return -1
    av = (1 << rc) - 1
    wit = orc(full, av)
    if wit < 0:
        return None
    inc = []
    ai = inc.append
    cl = full
    for r in range(rc):
        if cl == 0:
            break
        bit_r = 1 << r
        if wit & bit_r:
            ai(r)
            cl &= ~rw[r]
            nc = nc_[r]
            av &= nc if nc is not None else nco(r)
            wit &= ~bit_r
            continue
        rm = rw[r]
        if rm == 0 or rm & ~cl:
            continue
        nc = nc_[r]
        if nc is None:
            nc = nco(r)
        w2 = orc(cl & ~rm, av & nc)
        if w2 >= 0:
            ai(r)
            cl &= ~rm
            av &= nc
            wit = w2
        else:
            av &= ~bit_r      # forbid r for later orc calls
    return inc
def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        names = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
        in_path = os.path.join("/input", names[0])
        base = names[0]
        out_id = base[:-3] if base.endswith(".in") else base
        out_path = os.path.join("/output", out_id + ".out")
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
    payload = ("\n".join(out_lines) + "\n").encode()
    try:
        fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    except FileNotFoundError:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    os.write(fd, payload)
    os.close(fd)
if __name__ == "__main__":
    main(sys.argv)
    os._exit(0)
