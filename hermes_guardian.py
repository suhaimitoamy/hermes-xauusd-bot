import sqlite3
import urllib.request
import urllib.parse
import json
import time
import os
import sys
from datetime import datetime, timedelta

sys.path.append('/root/amy-market-data')
import market_structure

DB_PATH = '/root/amy-market-data/xauusd_bot.sqlite'
ENV_PATH = '/root/.hermes/.env'
SYMBOL = 'XAU/USD'
STATE_FILE = '/root/amy-market-data/last_alert.json'

def get_env(key):
    try:
        with open(ENV_PATH, 'r') as f:
            for line in f:
                if line.startswith(f"{key}="):
                    return line.strip().split('=', 1)[1]
    except:
        pass
    return None

def send_telegram(text):
    token = get_env('TELEGRAM_BOT_TOKEN')
    chat_id = get_env('TELEGRAM_HOME_CHANNEL')
    if not token or not chat_id: return
    
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({'chat_id': chat_id, 'text': text, 'parse_mode': 'Markdown'}).encode()
    try:
        urllib.request.urlopen(url, data=data)
    except Exception as e:
        print("Telegram error:", e)

def fetch_latest_candles(api_key):
    url = f"https://api.twelvedata.com/time_series?symbol={SYMBOL}&interval=5min&outputsize=5&apikey={api_key}"
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req) as res:
            data = json.loads(res.read().decode())
            return data.get('values', [])
    except Exception as e:
        print("API Error:", e)
        return []

def get_candles_from_db(con, tf='M5', limit=150):
    cur = con.cursor()
    rows = cur.execute(f"SELECT open_time, open, high, low, close FROM candles WHERE timeframe='{tf}' AND symbol='{SYMBOL}' ORDER BY open_time DESC LIMIT {limit}").fetchall()
    candles = []
    for r in reversed(rows):
        candles.append({'time': r[0], 'open': r[1], 'high': r[2], 'low': r[3], 'close': r[4]})
    return candles

def run_once():
    api_key = get_env('TWELVEDATA_API_KEY')
    if not api_key: return
    
    con = sqlite3.connect(DB_PATH)
    try:
        now = datetime.now()
        latest = fetch_latest_candles(api_key)
        if latest:
            cur = con.cursor()
            for row in reversed(latest):
                dt_str = row['datetime']
                if len(dt_str) == 10: dt_str += " 00:00:00"
                try: dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
                except: continue
                
                close_time = (dt + timedelta(minutes=5)).strftime('%Y-%m-%d %H:%M:%S')
                cur.execute("""
                INSERT OR REPLACE INTO candles (symbol, timeframe, open_time, close_time, open, high, low, close, volume_tick, is_closed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """, (SYMBOL, 'M5', dt_str, close_time, float(row['open']), float(row['high']), float(row['low']), float(row['close']), int(float(row.get('volume', 0)))))
            con.commit()
            
            cs = get_candles_from_db(con, 'M5', 150)
            if len(cs) > 30:
                sw = market_structure.swings(cs)
                st = market_structure.detect_structure(cs, sw)
                fvgs = market_structure.detect_fvg(cs)
                
                state = {'last_break_time': '', 'last_fvg_time': ''}
                if os.path.exists(STATE_FILE):
                    with open(STATE_FILE, 'r') as f:
                        state = json.load(f)
                
                alert_msgs = []
                
                last_break = st.get('last')
                if last_break and last_break.get('valid'):
                    break_time = cs[last_break['index']]['time']
                    if last_break['index'] >= len(cs) - 3 and state['last_break_time'] != break_time:
                        direction = "📈 *BULLISH*" if last_break['dir'] == 'BULLISH' else "📉 *BEARISH*"
                        alert_msgs.append(f"{direction} {last_break['kind']} terdeteksi di level {last_break['price']:.2f}")
                        state['last_break_time'] = break_time
                        
                if fvgs:
                    last_fvg = fvgs[-1]
                    fvg_time = cs[last_fvg['index']]['time']
                    if last_fvg['status'] == 'FRESH' and last_fvg['index'] >= len(cs) - 3 and state['last_fvg_time'] != fvg_time:
                        direction = "🟢 *BULLISH*" if last_fvg['type'] == 'BULLISH' else "🔴 *BEARISH*"
                        alert_msgs.append(f"{direction} Fresh FVG terbentuk di zona {last_fvg['bottom']:.2f} - {last_fvg['top']:.2f}")
                        state['last_fvg_time'] = fvg_time
                        
                if alert_msgs:
                    full_msg = "⚠️ *Hermes Market Update (M5)* ⚠️\n\n" + "\n".join(alert_msgs) + "\n\n_Pantau chart sekarang!_"
                    send_telegram(full_msg)
                    
                with open(STATE_FILE, 'w') as f:
                    json.dump(state, f)
                    
    except Exception as e:
        print("Error:", e)
    finally:
        con.close()

if __name__ == '__main__':
    run_once()
