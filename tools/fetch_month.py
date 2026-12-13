#!/usr/bin/env python3
"""Fetch one month of Dukascopy 1-minute BID candles for PAIR, one file per day.
Each day is saved to data/cache/<PAIR>-YYYY-MM-DD.bi5 and committed right away,
so a stopped run never loses finished days. Usage: PAIR=GBPUSD fetch_month.py 2026 3"""
import os, sys, subprocess, datetime as dt, time, random
sys.path.insert(0, os.path.dirname(__file__))
import dukascopy as D
y, m = int(sys.argv[1]), int(sys.argv[2])
pair = os.environ.get("PAIR", "GBPUSD")
day = dt.date(y, m, 1); today = dt.date.today()
def push(msg):
    subprocess.run(["git", "add", "data/cache"], check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-qm", msg], check=True)
    for i in range(40):
        if subprocess.run(["git", "push", "-q"]).returncode == 0:
            return True
        subprocess.run(["git", "pull", "-q", "--rebase"])
        time.sleep(random.uniform(2, 8))
    print("push failed, will retry with the next batch")
    return False
todo = 0
while day.month == m and day < today:
    if day.weekday() != 5:
        path = os.path.join("data/cache", f"{pair}-{day.isoformat()}.bi5")
        if not os.path.exists(path):
            D.fetch_day(day)
            todo += 1
            if todo >= 5 and push(f"{pair} to {day.isoformat()}"):
                todo = 0
    day += dt.timedelta(days=1)
if not push(f"{pair} {y}-{m:02d} done") and todo:
    raise SystemExit("push failed")
print("done", y, m)
