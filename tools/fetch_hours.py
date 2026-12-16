#!/usr/bin/env python3
"""Download Dukascopy hourly BID candles (one file per month) for several pairs
and write data/hours/<PAIR>.csv with: unix_seconds,open,high,low,close (UTC)."""
import lzma, struct, sys, time, urllib.request, urllib.error, os, datetime as dt
PAIRS = sys.argv[1].split(",")
Y0, Y1 = int(sys.argv[2]), int(sys.argv[3])
URL = "https://datafeed.dukascopy.com/datafeed/{p}/{y}/{m:02d}/BID_candles_hour_1.bi5"
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for a in range(12):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b""
            print("http", e.code, url, flush=True)
        except Exception as e:
            print("error", e, url, flush=True)
        time.sleep(min(60, 3 * (a + 1)))
    raise RuntimeError("gave up " + url)
os.makedirs("data/hours", exist_ok=True)
now = dt.datetime.now(dt.timezone.utc)
import subprocess
def push(msg):
    subprocess.run(["git", "add", "data/hours"])
    if subprocess.run(["git", "commit", "-qm", msg]).returncode != 0:
        return
    for i in range(20):
        if subprocess.run(["git", "push", "-q"]).returncode == 0:
            return
        subprocess.run(["git", "pull", "-q", "--rebase"]); time.sleep(3 + i)
for p in PAIRS:
    scale = 1e3 if p.endswith("JPY") else 1e5
    for y in range(Y0, Y1 + 1):
      out = f"data/hours/{p}-{y}.csv"
      if os.path.exists(out):
          continue
      rows = []
      for m in range(12):
            if (y, m + 1) >= (now.year, now.month):
                continue
            raw = get(URL.format(p=p, y=y, m=m))
            time.sleep(0.2)
            if not raw:
                print(p, y, m + 1, "missing", flush=True); continue
            data = lzma.decompress(raw)
            start = int(dt.datetime(y, m + 1, 1, tzinfo=dt.timezone.utc).timestamp())
            for i in range(0, len(data) - 23, 24):
                sec, o, c, lo, hi, vol = struct.unpack(">5if", data[i:i + 24])
                if vol <= 0:
                    continue
                rows.append(f"{start+sec},{o/scale:.5f},{hi/scale:.5f},{lo/scale:.5f},{c/scale:.5f}")
      open(out, "w").write("\n".join(rows) + "\n")
      print(p, y, len(rows), "hours", flush=True)
      push(f"Hourly {p} {y}")
