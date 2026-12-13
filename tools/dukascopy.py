#!/usr/bin/env python3
"""Build data/eurusd-m5.bin from Dukascopy's free EUR/USD history.

Downloads Dukascopy's daily 1-minute BID candle files, joins them into
5-minute candles (UTC) and writes one compact file the app loads as its
fixed backtest data.

File format (little endian):
  4 bytes  magic "XRG1"
  4 bytes  n (uint32)
  n uint32 candle open time, minutes since 1970-01-01 UTC
  n float32 open, then n high, n low, n close

Usage: python3 tools/dukascopy.py 2015-01-01 2025-12-31
"""
import lzma, struct, sys, time, urllib.request, urllib.error, datetime as dt, array, os
DELAY = float(os.environ.get("DELAY", "0.3"))

PAIR = os.environ.get("PAIR", "EURUSD")
BASE = "https://datafeed.dukascopy.com/datafeed/" + PAIR + "/{y}/{m:02d}/{d:02d}/BID_candles_min_1.bi5"

def fetch_day(day):
    """Raw bi5 bytes for one day, cached on disk so a restart never downloads it twice."""
    cache = os.path.join(os.environ.get("CACHE", "data/cache"), ("" if PAIR=="EURUSD" else PAIR+"-") + f"{day.isoformat()}.bi5")
    if os.path.exists(cache):
        return open(cache, "rb").read()
    url = BASE.format(y=day.year, m=day.month - 1, d=day.day)  # Dukascopy months are 0-based
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(40):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raw = b""
                break
        except Exception:
            pass
        time.sleep(min(90, 3 * (attempt + 1)))  # rate limit or dropped connection: wait and retry
    else:
        raise RuntimeError(f"gave up on {day}")
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    open(cache, "wb").write(raw)
    time.sleep(DELAY)
    return raw

def day_minutes(day):
    raw = fetch_day(day)
    if not raw:
        return []
    data = lzma.decompress(raw)
    start = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp())
    out = []
    for i in range(0, len(data) - 23, 24):
        sec, o, c, lo, hi, vol = struct.unpack(">5if", data[i:i + 24])
        if vol <= 0:  # no trading that minute (weekends, holidays)
            continue
        out.append((start + sec, o / 1e5, hi / 1e5, lo / 1e5, c / 1e5))
    return out

def to_m5(mins):
    bars = []
    for t, o, h, l, c in mins:
        b = t - t % 300
        if bars and bars[-1][0] == b:
            B = bars[-1]
            B[2] = max(B[2], h); B[3] = min(B[3], l); B[4] = c
        else:
            bars.append([b, o, h, l, c])
    return bars

def main(a, b, out="data/eurusd-m5.bin"):
    d0 = dt.date.fromisoformat(a); d1 = dt.date.fromisoformat(b)
    T = array.array("I"); O = array.array("f"); H = array.array("f"); L = array.array("f"); C = array.array("f")
    day = d0
    while day <= d1:
        if day.weekday() != 5:  # Saturday has no data
            for t, o, h, l, c in to_m5(day_minutes(day)):
                T.append(t // 60); O.append(o); H.append(h); L.append(l); C.append(c)
        if day.day == 1:
            print(day.isoformat(), len(T), "bars", flush=True)
        day += dt.timedelta(days=1)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "wb") as f:
        f.write(b"XRG1"); f.write(struct.pack("<I", len(T)))
        for arr in (T, O, H, L, C):
            if sys.byteorder != "little":
                arr.byteswap()
            f.write(arr.tobytes())
    print("wrote", out, len(T), "bars")

if __name__ == "__main__":
    main(*sys.argv[1:4])
