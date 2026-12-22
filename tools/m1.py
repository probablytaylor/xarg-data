"""xarg-data 1-minute chunk format: bid + ask candles for one instrument and one part of a month.

File = xz( one JSON header line + columns ). Prices are integers in 'points' (header "point" gives the size of one
point, e.g. 0.00001). Columns are little-endian arrays of n values, delta-coded so they compress well:
  dt  int32  minute offset from t0 (first value), then gaps between rows
  bo  int32  bid open, as change from the previous bid close (first value absolute)
  bh  int32  bid high above max(open, close)        bl  int32  bid low below min(open, close)
  bc  int32  bid close minus bid open
  ao, ah, al, ac  int32  ask minus bid for open/high/low/close
  bv, av  float32  bid and ask volume exactly as Dukascopy gives them
Rows are kept when either side traded in that minute. decode() returns plain lists with real integer prices.
"""
import json, lzma, struct, sys
from array import array
COLS = ("dt", "bo", "bh", "bl", "bc", "ao", "ah", "al", "ac")
def _arr(code, vals):
    a = array(code, vals)
    if sys.byteorder != "little": a.byteswap()
    return a.tobytes()
def encode(meta, rows):
    """rows: list of (t_seconds, bo, bh, bl, bc, ao, ah, al, ac, bv, av) sorted by time; meta must hold t0 and point."""
    c = {k: [] for k in COLS}; pt = pc = None
    for t, bo, bh, bl, bc, ao, ah, al, ac, bv, av in rows:
        m = (t - meta["t0"])//60
        c["dt"].append(m if pt is None else m - pt); pt = m
        c["bo"].append(bo if pc is None else bo - pc); pc = bc
        c["bh"].append(bh - max(bo, bc)); c["bl"].append(min(bo, bc) - bl); c["bc"].append(bc - bo)
        c["ao"].append(ao - bo); c["ah"].append(ah - bh); c["al"].append(al - bl); c["ac"].append(ac - bc)
    head = dict(meta, n=len(rows), format="xm1-1", cols=list(COLS) + ["bv", "av"])
    body = b"".join(_arr("i", c[k]) for k in COLS) + _arr("f", [r[9] for r in rows]) + _arr("f", [r[10] for r in rows])
    return lzma.compress(json.dumps(head).encode() + b"\n" + body, preset=9 | lzma.PRESET_EXTREME)
def decode(blob):
    raw = lzma.decompress(blob); i = raw.index(b"\n"); head = json.loads(raw[:i]); n = head["n"]; body = raw[i+1:]
    def col(k, code):
        a = array(code); a.frombytes(body[k*4*n:(k+1)*4*n])
        if sys.byteorder != "little": a.byteswap()
        return a
    d = {name: col(k, "i") for k, name in enumerate(COLS)}; bv = col(9, "f"); av = col(10, "f")
    out = dict(t=[], bo=[], bh=[], bl=[], bc=[], ao=[], ah=[], al=[], ac=[], bv=list(bv), av=list(av)); m = 0; pc = 0
    for j in range(n):
        m = d["dt"][j] if j == 0 else m + d["dt"][j]
        bo = d["bo"][j] if j == 0 else pc + d["bo"][j]; bc = bo + d["bc"][j]; pc = bc
        bh = max(bo, bc) + d["bh"][j]; bl = min(bo, bc) - d["bl"][j]
        out["t"].append(head["t0"] + 60*m); out["bo"].append(bo); out["bh"].append(bh); out["bl"].append(bl); out["bc"].append(bc)
        out["ao"].append(bo + d["ao"][j]); out["ah"].append(bh + d["ah"][j]); out["al"].append(bl + d["al"][j]); out["ac"].append(bc + d["ac"][j])
    return head, out
