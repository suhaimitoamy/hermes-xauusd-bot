import math
from typing import List, Dict, Any

def atr(candles: List[Dict], period: int = 14) -> float:
    tr = []
    for c in candles[-period:]:
        tr.append(c['high'] - c['low'])
    if not tr: return 0.5
    return sum(tr) / len(tr)

def body_ratio(c: Dict) -> float:
    rng = max(c['high'] - c['low'], 0.0001)
    body = abs(c['close'] - c['open'])
    return body / rng

def swings(candles: List[Dict], left: int = 3, right: int = 3) -> Dict[str, List[Dict]]:
    highs = []
    lows = []
    for i in range(left, len(candles) - right):
        c = candles[i]
        is_high = True
        is_low = True
        
        for j in range(1, left + 1):
            if c['high'] <= candles[i-j]['high']: is_high = False
            if c['low'] >= candles[i-j]['low']: is_low = False
            
        for j in range(1, right + 1):
            if c['high'] <= candles[i+j]['high']: is_high = False
            if c['low'] >= candles[i+j]['low']: is_low = False
            
        if is_high:
            h_c = dict(c)
            h_c['index'] = i
            highs.append(h_c)
        if is_low:
            l_c = dict(c)
            l_c['index'] = i
            lows.append(l_c)
            
    return {'highs': highs, 'lows': lows}

def detect_structure(candles: List[Dict], sw: Dict) -> Dict:
    trend = 'NEUTRAL'
    last_break = None
    a = atr(candles)
    
    for i in range(1, len(candles)):
        c = candles[i]
        
        ph = next((x for x in reversed(sw['highs']) if x['index'] < i - 1), None)
        pl = next((x for x in reversed(sw['lows']) if x['index'] < i - 1), None)
        
        br = body_ratio(c)
        body = abs(c['close'] - c['open'])
        has_disp = body >= (a * 0.8) or br >= 0.55
        
        if last_break and last_break.get('valid') and not last_break.get('failed'):
            if (last_break['dir'] == 'BULLISH' and c['close'] < last_break['price']) or \
               (last_break['dir'] == 'BEARISH' and c['close'] > last_break['price']):
                last_break['failed'] = True
                last_break['breakType'] = 'BREAK_FAILED'
                trend = 'NEUTRAL'
                
        if ph and c['high'] > ph['high']:
            is_close_above = c['close'] > ph['high']
            valid = is_close_above and has_disp
            sweep_only = not is_close_above
            
            if valid or sweep_only:
                last_break = {
                    'kind': 'CHOCH' if trend == 'BEARISH' else 'BOS',
                    'dir': 'BULLISH',
                    'price': ph['high'],
                    'index': i,
                    'valid': valid,
                    'sweepOnly': sweep_only,
                    'failed': False,
                    'hasDisplacement': has_disp,
                    'breakType': 'VALID_BREAK' if valid else 'SWEEP_ONLY',
                }
                if valid: trend = 'BULLISH'
                
        if pl and c['low'] < pl['low']:
            is_close_below = c['close'] < pl['low']
            valid = is_close_below and has_disp
            sweep_only = not is_close_below
            
            if valid or sweep_only:
                last_break = {
                    'kind': 'CHOCH' if trend == 'BULLISH' else 'BOS',
                    'dir': 'BEARISH',
                    'price': pl['low'],
                    'index': i,
                    'valid': valid,
                    'sweepOnly': sweep_only,
                    'failed': False,
                    'hasDisplacement': has_disp,
                    'breakType': 'VALID_BREAK' if valid else 'SWEEP_ONLY',
                }
                if valid: trend = 'BEARISH'
                
    return {'trend': trend, 'last': last_break}

def detect_fvg(candles: List[Dict]) -> List[Dict]:
    a = atr(candles)
    out = []
    
    start_idx = max(2, len(candles) - 80)
    for i in range(start_idx, len(candles)):
        x = candles[i-2]
        m = candles[i-1]
        z = candles[i]
        
        body = abs(m['close'] - m['open'])
        if body <= a * 0.55:
            continue
            
        is_bull = x['high'] < z['low']
        is_bear = x['low'] > z['high']
        
        if not is_bull and not is_bear:
            continue
            
        fvg = {
            'type': 'BULLISH' if is_bull else 'BEARISH',
            'bottom': x['high'] if is_bull else z['high'],
            'top': z['low'] if is_bull else x['low'],
            'index': i,
            'status': 'FRESH'
        }
        fvg['mid'] = (fvg['top'] + fvg['bottom']) / 2
        
        min_p = float('inf')
        max_p = float('-inf')
        
        for k in range(i+1, len(candles)):
            if candles[k]['low'] < min_p: min_p = candles[k]['low']
            if candles[k]['high'] > max_p: max_p = candles[k]['high']
            
        if is_bull:
            if min_p < fvg['bottom']: fvg['status'] = 'BROKEN'
            elif min_p < fvg['mid']: fvg['status'] = 'MITIGATED'
            elif min_p <= fvg['top']: fvg['status'] = 'TESTED'
        else:
            if max_p > fvg['top']: fvg['status'] = 'BROKEN'
            elif max_p > fvg['mid']: fvg['status'] = 'MITIGATED'
            elif max_p >= fvg['bottom']: fvg['status'] = 'TESTED'
            
        if fvg['status'] != 'BROKEN':
            out.append(fvg)
            
    return out[-8:]

def detect_ob(candles: List[Dict], st: Dict) -> List[Dict]:
    if not st.get('last'): return []
    i = st['last']['index']
    direction = st['last']['dir']
    start = max(0, i - 18)
    leg = candles[start:i]
    
    ob_c = None
    ob_i = -1
    
    if direction == 'BULLISH':
        for k in range(len(leg)-1, -1, -1):
            if leg[k]['close'] < leg[k]['open']:
                ob_c = leg[k]
                ob_i = start + k
                break
    else:
        for k in range(len(leg)-1, -1, -1):
            if leg[k]['close'] > leg[k]['open']:
                ob_c = leg[k]
                ob_i = start + k
                break
                
    if not ob_c: return []
    
    ob = {
        'type': direction,
        'bottom': ob_c['low'],
        'top': ob_c['high'],
        'index': ob_i,
        'status': 'FRESH',
        'mid': (ob_c['high'] + ob_c['low']) / 2
    }
    
    min_p = float('inf')
    max_p = float('-inf')
    for k in range(i+1, len(candles)):
        if candles[k]['low'] < min_p: min_p = candles[k]['low']
        if candles[k]['high'] > max_p: max_p = candles[k]['high']
        
    if direction == 'BULLISH':
        if min_p < ob['bottom']: ob['status'] = 'BROKEN'
        elif min_p < ob['mid']: ob['status'] = 'MITIGATED'
        elif min_p <= ob['top']: ob['status'] = 'TESTED'
    else:
        if max_p > ob['top']: ob['status'] = 'BROKEN'
        elif max_p > ob['mid']: ob['status'] = 'MITIGATED'
        elif max_p >= ob['bottom']: ob['status'] = 'TESTED'
        
    if ob['status'] != 'BROKEN':
        return [ob]
    return []
