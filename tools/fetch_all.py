#!/usr/bin/env python3
"""Worker for the "Fetch prices" workflow.

Downloads Dukascopy BID and ASK candles for every market in tools/markets.py and stores them in one format:
  data/h1/<SYM>/<SYM>-<YYYY>.xz              hourly candles, one file per year
  data/m1/<SYM>/<YYYY>/<SYM>-<YYYY-MM-DD>.xz  1-minute candles, one file per week-sized part of a month
                                             (days 1-7, 8-14, 15-21, 22-end; the date is the part's first day)
Every finished file is committed and pushed straight away, so a stopped run only loses the part it was on.
A file that already exists is never downloaded again, so the workflow can be re-run at any time to resume.

  fetch_all.py work <worker> <workers> <minutes>   do this worker's share for up to <minutes>
  fetch_all.py count                               print how many files are still to do
The source allows roughly one file every 30-60 seconds per machine, so the work is spread over many workers.
"""
import os, sys, time, random, lzma, struct, subprocess, calendar, datetime as dt, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1
from markets import MARKETS, Y0, Y1

BASE = "https://datafeed.dukascopy.com/datafeed/"
TODAY = dt.datetime.now(dt.timezone.utc).date()
PARTS = ((1, 7), (8, 14), (15, 21), (22, 31))
BR = os.environ.get("GITHUB_REF_NAME", "")
DRY = os.environ.get("DRY") == "1"
POINT = dict(MARKETS)

def all_tasks():
    out = [("h1", s, y, 0, 0) for s, _ in MARKETS for y in range(Y0, Y1 + 1)]
    out += [("m1", s, y, m, p) for s, _ in MARKETS for y in range(Y0, Y1 + 1) for m in range(1, 13) for p in range(4)]
    return out

def part_days(y, m, p):
    a, b = PARTS[p]; b = min(b, calendar.monthrange(y, m)[1])
    return [dt.date(y, m, d) for d in range(a, b + 1)]

def path(t):
    kind, s, y, m, p = t
    if kind == "h1": return f"data/h1/{s}/{s}-{y}.xz"
    return f"data/m1/{s}/{y}/{s}-{y}-{m:02d}-{PARTS[p][0]:02d}.xz"

def ready(t):
    kind, s, y, m, p = t
    if kind == "h1": return y < TODAY.year or TODAY.month > 1
    return part_days(y, m, p)[-1] <= TODAY - dt.timedelta(days=2)

_empty_years = {}
def year_is_empty(s, y):
    """True when the hourly file says this market has no prices at all in that year (so there is nothing to fetch)."""
    k = (s, y)
    if k not in _empty_years:
        f = path(("h1", s, y, 0, 0)); v = False
        if os.path.exists(f):
            try: v = m1.decode(open(f, "rb").read())[0]["n"] == 0
            except Exception: v = False
        _empty_years[k] = v
    return _empty_years[k]

def todo(t):
    if os.path.exists(path(t)) or not ready(t): return False
    return not (t[0] == "m1" and year_is_empty(t[1], t[2]))

def get(url, patience=1200):
    """Raw bi5 bytes, or b"" when the source has no file. Waits out the source's rate limit (HTTP 503)."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    deadline = time.time() + patience; empties = 0
    while True:
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
            if not raw:
                empties += 1
                if empties >= 2: return b""
            else:
                try:
                    if len(lzma.decompress(raw)) % 24 == 0: return raw
                except lzma.LZMAError:
                    pass                                   # cut-off download: try again
        except urllib.error.HTTPError as e:
            if e.code == 404: return b""
        except Exception:
            pass
        if time.time() > deadline: raise RuntimeError("gave up on " + url)
        time.sleep(4 + random.random()*3)

def parse(raw, base):
    out = {}
    if raw:
        d = lzma.decompress(raw)
        for i in range(0, len(d) - 23, 24):
            sec, o, c, lo, hi, vol = struct.unpack(">5if", d[i:i + 24])
            out[base + sec] = (o, hi, lo, c, vol)
    return out

def merge(bid, ask):
    rows = []
    for t in sorted(set(bid) | set(ask)):
        b = bid.get(t); a = ask.get(t)
        if b is None: b = a[:4] + (0.0,)
        if a is None: a = b[:4] + (0.0,)
        if b[4] <= 0 and a[4] <= 0: continue               # nobody traded in this candle
        rows.append((t,) + b[:4] + a[:4] + (b[4], a[4]))
    return rows

def epoch(y, m, d): return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp())

def build(t):
    kind, s, y, m, p = t; rows = []; one_sided = []
    meta = dict(symbol=s, kind=kind, year=y, point=POINT[s], source="dukascopy", made=TODAY.isoformat())
    if kind == "h1":
        months = [k for k in range(1, 13) if (y, k) < (TODAY.year, TODAY.month)]
        meta.update(t0=epoch(y, 1, 1), months=months)
        for k in months:
            u = f"{BASE}{s}/{y}/{k - 1:02d}/"                # the source counts months from 0
            bid = get(u + "BID_candles_hour_1.bi5"); ask = get(u + "ASK_candles_hour_1.bi5")
            if bool(bid) != bool(ask): one_sided.append(f"{y}-{k:02d}")
            rows += merge(parse(bid, epoch(y, k, 1)), parse(ask, epoch(y, k, 1)))
    else:
        days = part_days(y, m, p)
        meta.update(t0=epoch(y, m, days[0].day), month=m, first_day=days[0].day, last_day=days[-1].day)
        for day in days[: int(os.environ.get("LIMIT_DAYS", "99"))]:
            if day.weekday() == 5: continue                 # Saturday: markets closed
            u = f"{BASE}{s}/{y}/{m - 1:02d}/{day.day:02d}/"
            bid = get(u + "BID_candles_min_1.bi5"); ask = get(u + "ASK_candles_min_1.bi5")
            if bool(bid) != bool(ask): one_sided.append(day.isoformat())
            rows += merge(parse(bid, epoch(y, m, day.day)), parse(ask, epoch(y, m, day.day)))
    if one_sided: meta["one_sided"] = one_sided             # only one of bid/ask existed: both sides hold the same prices
    return m1.encode(meta, rows), len(rows)

def sh(*a): return subprocess.run(a).returncode

def save(f, blob, msg):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "wb") as fh: fh.write(blob)
    if DRY: return True
    sh("git", "add", f); sh("git", "commit", "-qm", msg)
    for _ in range(40):
        if sh("git", "push", "-q", "origin", "HEAD:refs/heads/" + BR) == 0: return True
        sh("git", "pull", "-q", "--rebase", "origin", BR); time.sleep(random.uniform(2, 10))
    print("push failed for now; it goes with the next one", flush=True)
    return False

def work(w, n, minutes):
    stop = time.time() + minutes*60; done = failed = streak = 0
    for i, t in enumerate(all_tasks()):
        if i % n != w or not todo(t): continue
        if time.time() > stop: print("time is up", flush=True); break
        t0 = time.time()
        try:
            blob, rows = build(t)
        except Exception as e:
            failed += 1; streak += 1; print("FAILED", path(t), e, flush=True)
            if streak >= 4: print("four failures in a row, stopping this worker", flush=True); break
            continue
        streak = 0; done += 1
        save(path(t), blob, f"{t[1]} {os.path.basename(path(t))[len(t[1]) + 1:-3]} ({t[0]})")
        print(f"{path(t)}  {rows} candles  {len(blob)} bytes  {time.time() - t0:.0f}s", flush=True)
    print(f"worker {w}: {done} files saved, {failed} failed", flush=True)

if __name__ == "__main__":
    if sys.argv[1] == "count": print(sum(todo(t) for t in all_tasks()))
    else: work(int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]))
