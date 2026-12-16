#!/usr/bin/env python3
"""Download Dukascopy hourly BID candles (one file per month) for several pairs
and write data/hours/<PAIR>.csv with: unix_seconds,open,high,low,close (UTC)."""
import lzma, struct, sys, time, urllib.request, urllib.error, os, datetime as dt
PAIRS = sys.argv[1].split(",")
Y0, Y1 = int(sys.argv[2]), int(sys.argv[3])
URL = "https://datafeed.dukascopy.com/datafeed/{p}/{y}/{m:02d}/BID_candles_hour_1.bi5"
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for a in range(30):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b""
        except Exception:
            pass
        time.sleep(min(60, 3 * (a + 1)))
    raise RuntimeError("gave up " + url)
os.makedirs("data/hours", exist_ok=True)
now = dt.datetime.now(dt.timezone.utc)
for p in PAIRS:
    scale = 1e3 if p.endswith("JPY") else 1e5
    rows = []
    for y in range(Y0, Y1 + 1):
        for m in range(12):
            if (y, m + 1) >= (now.year, now.month):
                continue
            raw = get(URL.format(p=p, y=y, m=m))
            time.sleep(0.3)
            if not raw:
                print(p, y, m + 1, "missing"); continue
            data = lzma.decompress(raw)
            start = int(dt.datetime(y, m + 1, 1, tzinfo=dt.timezone.utc).timestamp())
            for i in range(0, len(data) - 23, 24):
                sec, o, c, lo, hi, vol = struct.unpack(">5if", data[i:i + 24])
                if vol <= 0:
                    continue
                rows.append(f"{start+sec},{o/scale:.5f},{hi/scale:.5f},{lo/scale:.5f},{c/scale:.5f}")
    open(f"data/hours/{p}.csv", "w").write("\n".join(rows) + "\n")
    print(p, len(rows), "hours")
