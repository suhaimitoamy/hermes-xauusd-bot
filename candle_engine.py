import sqlite3
import csv
import glob
import os
import urllib.request
import json
from datetime import datetime, timedelta, timezone

DB_PATH = '/root/amy-market-data/xauusd_bot.sqlite'
ENV_PATH = '/root/.hermes/.env'
CSV_GLOB = '/sdcard/Download/**/DAT_MT_XAUUSD_M1_*.csv'
SYMBOL = 'XAU/USD'

def get_api_key():
    try:
        with open(ENV_PATH, 'r') as f:
            for line in f:
                if line.startswith('TWELVEDATA_API_KEY='):
                    return line.strip().split('=', 1)[1]
    except Exception:
        pass
    return None

def parse_csv_date(date_str, time_str):
    try:
        y, m, d = map(int, date_str.split('.'))
        hh, mm = map(int, time_str.split(':'))
        return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)
    except:
        return None

def get_bucket(dt, tf):
    if tf == 'M1': return dt
    if tf == 'M5': return dt.replace(minute=dt.minute - (dt.minute % 5), second=0, microsecond=0)
    if tf == 'M15': return dt.replace(minute=dt.minute - (dt.minute % 15), second=0, microsecond=0)
    if tf == 'H1': return dt.replace(minute=0, second=0, microsecond=0)
    if tf == 'H4': return dt.replace(hour=dt.hour - (dt.hour % 4), minute=0, second=0, microsecond=0)
    if tf == 'D1': return dt.replace(hour=0, minute=0, second=0, microsecond=0)
    return dt

def process_csv_files(con):
    files = glob.glob(CSV_GLOB, recursive=True)
    files.sort()
    
    print(f"Found {len(files)} CSV files.")
    
    timeframes = ['M1', 'M5', 'M15', 'H1', 'H4', 'D1']
    buckets = {tf: {} for tf in timeframes}
    
    for fpath in files:
        if '2026' not in fpath:
            continue
        print(f"Processing {fpath}...")
        try:
            with open(fpath, 'r') as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) < 7: continue
                    dt = parse_csv_date(row[0], row[1])
                    if not dt: continue
                    
                    o, h, l, c, v = map(float, row[2:7])
                    
                    for tf in timeframes:
                        bdt = get_bucket(dt, tf)
                        if bdt not in buckets[tf]:
                            buckets[tf][bdt] = {'o': o, 'h': h, 'l': l, 'c': c, 'v': v}
                        else:
                            b = buckets[tf][bdt]
                            b['h'] = max(b['h'], h)
                            b['l'] = min(b['l'], l)
                            b['c'] = c
                            b['v'] += v
        except Exception as e:
            print(f"Error reading {fpath}: {e}")

    print("Inserting CSV data into SQLite...")
    cur = con.cursor()
    count = 0
    for tf in timeframes:
        for bdt, data in buckets[tf].items():
            open_time = bdt.strftime('%Y-%m-%d %H:%M:%S')
            
            delta = timedelta(minutes=1)
            if tf == 'M5': delta = timedelta(minutes=5)
            elif tf == 'M15': delta = timedelta(minutes=15)
            elif tf == 'H1': delta = timedelta(hours=1)
            elif tf == 'H4': delta = timedelta(hours=4)
            elif tf == 'D1': delta = timedelta(days=1)
            
            close_time = (bdt + delta).strftime('%Y-%m-%d %H:%M:%S')
            
            cur.execute("""
            INSERT OR REPLACE INTO candles (symbol, timeframe, open_time, close_time, open, high, low, close, volume_tick, is_closed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (SYMBOL, tf, open_time, close_time, data['o'], data['h'], data['l'], data['c'], int(data['v'])))
            count += 1
            
            if count % 5000 == 0:
                con.commit()
    
    con.commit()
    print(f"Inserted {count} candles from CSV.")

def download_missing_data(con):
    api_key = get_api_key()
    if not api_key:
        print("No TwelveData API key found. Skipping download.")
        return
        
    print("Downloading June data from TwelveData...")
    # Skipping M1 because TwelveData free tier restricts historical M1 beyond 1 month
    td_tfs = {'M5':'5min', 'M15':'15min', 'H1':'1h', 'H4':'4h', 'D1':'1day'}
    
    cur = con.cursor()
    count = 0
    
    for my_tf, td_tf in td_tfs.items():
        url = f"https://api.twelvedata.com/time_series?symbol=XAU/USD&interval={td_tf}&start_date=2026-06-01&end_date=2026-06-30&outputsize=5000&apikey={api_key}"
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req) as response:
                data = json.loads(response.read().decode())
                
            if 'values' in data:
                for row in data['values']:
                    dt_str = row['datetime']
                    if len(dt_str) == 10:
                        dt_str += " 00:00:00"
                    
                    try:
                        dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
                    except:
                        continue
                        
                    delta = timedelta(minutes=5)
                    if my_tf == 'M15': delta = timedelta(minutes=15)
                    elif my_tf == 'H1': delta = timedelta(hours=1)
                    elif my_tf == 'H4': delta = timedelta(hours=4)
                    elif my_tf == 'D1': delta = timedelta(days=1)
                    
                    close_time = (dt + delta).strftime('%Y-%m-%d %H:%M:%S')
                    
                    cur.execute("""
                    INSERT OR REPLACE INTO candles (symbol, timeframe, open_time, close_time, open, high, low, close, volume_tick, is_closed)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """, (SYMBOL, my_tf, dt_str, close_time, float(row['open']), float(row['high']), float(row['low']), float(row['close']), int(float(row.get('volume', 0)))))
                    count += 1
        except Exception as e:
            print(f"Error fetching {my_tf}: {e}")
            
    con.commit()
    print(f"Inserted {count} candles from API.")

if __name__ == '__main__':
    con = sqlite3.connect(DB_PATH)
    con.execute("""
    CREATE TABLE IF NOT EXISTS candles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT,
        timeframe TEXT,
        open_time TEXT,
        close_time TEXT,
        open REAL,
        high REAL,
        low REAL,
        close REAL,
        volume_tick INTEGER,
        is_closed INTEGER,
        UNIQUE(symbol, timeframe, open_time)
    )
    """)
    process_csv_files(con)
    download_missing_data(con)
    con.close()
    print("Box engine process complete!")
