import sqlite3, json, urllib.request, os, urllib.error
from datetime import datetime, timezone

SUPABASE_URL = "https://wliecyxzlwhmtftnfnps.supabase.co"
SERVICE_ROLE = os.environ["SUPABASE_SERVICE_ROLE"]
DB = "xauusd_bot.sqlite"
TF_SEC = {"M5":300,"M15":900,"H1":3600,"H4":14400,"D1":86400}

def to_epoch(x):
    s = str(x).strip()
    for fmt, size in [("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d", 10)]:
        try:
            dt = datetime.strptime(s[:size], fmt).replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except:
            pass
    return 0

def upload(rows):
    url = SUPABASE_URL + "/rest/v1/candles?on_conflict=symbol,timeframe,open_time"
    req = urllib.request.Request(url, data=json.dumps(rows).encode(), method="POST")
    req.add_header("apikey", SERVICE_ROLE)
    req.add_header("Authorization", "Bearer " + SERVICE_ROLE)
    req.add_header("Content-Type", "application/json")
    req.add_header("Prefer", "resolution=merge-duplicates,return=minimal")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status
    except urllib.error.HTTPError as e:
        print("STATUS", e.code)
        print(e.read().decode())
        raise

con = sqlite3.connect(DB)
cur = con.cursor()

rows = cur.execute("""
select symbol, timeframe, open_time, close_time, open, high, low, close,
       coalesce(volume_tick, 0), coalesce(is_closed, 1)
from candles
where symbol='XAU/USD'
  and timeframe in ('M5','M15','H1','H4','D1')
  and open_time like '2026%'
order by timeframe, open_time
""").fetchall()

print("LOCAL ROWS", len(rows))

dedup = {}

for symbol, tf, open_time, close_time, o, h, l, c, volume_tick, is_closed in rows:
    ot = to_epoch(open_time)
    ct = to_epoch(close_time)
    if ot <= 0:
        continue
    if ct <= ot:
        ct = ot + TF_SEC.get(tf, 300)

    dedup[(symbol, tf, ot)] = {
        "symbol": symbol,
        "timeframe": tf,
        "open_time": ot,
        "close_time": ct,
        "open": float(o),
        "high": float(h),
        "low": float(l),
        "close": float(c),
        "volume_tick": int(volume_tick or 0),
        "is_closed": bool(is_closed),
    }

items = list(dedup.values())
print("DEDUP ROWS", len(items))

batch = []
total = 0

for row in items:
    batch.append(row)
    if len(batch) >= 50:
        upload(batch)
        total += len(batch)
        print("uploaded", total)
        batch = []

if batch:
    upload(batch)
    total += len(batch)

print("DONE uploaded", total)
