#!/usr/bin/env python3
"""NEAR/USD price tracker with 5% hourly move alerts and daily summaries.

Runs once per invocation and persists state in a local JSON file. Use cron every
5-15 minutes, or run in loop mode with --loop.
"""
import argparse, json, os, statistics, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

COINGECKO_URL = 'https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd'
DEFAULT_TOKENS = ['near']


def now_iso(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

def load_env_file(path='.env'):
    p=Path(path)
    if not p.exists(): return
    for line in p.read_text().splitlines():
        line=line.strip()
        if not line or line.startswith('#') or '=' not in line: continue
        k,v=line.split('=',1); os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

def fetch_prices(tokens):
    ids=','.join(tokens)
    req=urllib.request.Request(COINGECKO_URL.format(ids=ids), headers={'User-Agent':'near-price-tracker-bot/1.0'})
    with urllib.request.urlopen(req, timeout=20) as r:
        data=json.loads(r.read().decode())
    return {token: float(data[token]['usd']) for token in tokens if token in data and 'usd' in data[token]}

def post_webhook(url, text):
    if not url: return
    payload = json.dumps({'content': text}).encode()
    req=urllib.request.Request(url, data=payload, method='POST', headers={'Content-Type':'application/json','User-Agent':'near-price-tracker-bot/1.0'})
    with urllib.request.urlopen(req, timeout=20) as r:
        r.read()

def load_state(path):
    p=Path(path)
    if not p.exists(): return {'samples': [], 'last_daily_summary_date': None}
    return json.loads(p.read_text())

def save_state(path, state):
    p=Path(path); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(state, indent=2))

def prune_samples(samples, max_age_seconds=172800):
    cutoff=time.time()-max_age_seconds
    return [s for s in samples if s.get('ts',0) >= cutoff]

def pct(a,b):
    if b == 0: return 0.0
    return (a-b)/b*100

def analyze_and_alert(prices, state, threshold, webhook_url):
    ts=time.time(); iso=now_iso()
    samples=prune_samples(state.get('samples', []))
    alerts=[]
    for token, price in prices.items():
        token_samples=[s for s in samples if s['token']==token]
        older=[s for s in token_samples if s['ts'] <= ts-3600]
        ref=max(older, key=lambda s:s['ts']) if older else (token_samples[0] if token_samples else None)
        if ref:
            change=pct(price, ref['price'])
            if abs(change) >= threshold:
                alerts.append(f"🚨 {token.upper()}/USD moved {change:+.2f}% since {datetime.fromtimestamp(ref['ts'], timezone.utc).isoformat(timespec='minutes')}: ${ref['price']:.4f} → ${price:.4f}")
        samples.append({'token': token, 'price': price, 'ts': ts, 'iso': iso})
    state['samples']=prune_samples(samples)
    for alert in alerts:
        post_webhook(webhook_url, alert)
    return alerts

def maybe_daily_summary(state, webhook_url):
    today=datetime.now(timezone.utc).date().isoformat()
    if state.get('last_daily_summary_date') == today: return None
    lines=[f"📊 Daily crypto price summary ({today} UTC)"]
    samples=state.get('samples', [])
    by_token={}
    for s in samples: by_token.setdefault(s['token'], []).append(s)
    for token, arr in sorted(by_token.items()):
        day=[s for s in arr if datetime.fromtimestamp(s['ts'], timezone.utc).date().isoformat()==today]
        if not day: continue
        prices=[s['price'] for s in day]
        first=day[0]['price']; last=day[-1]['price']
        lines.append(f"- {token.upper()}: current ${last:.4f}, high ${max(prices):.4f}, low ${min(prices):.4f}, change {pct(last, first):+.2f}%")
    if len(lines)>1:
        text='\n'.join(lines)
        post_webhook(webhook_url, text)
        state['last_daily_summary_date']=today
        return text
    return None

def run_once(args):
    load_env_file(args.env)
    tokens=[t.strip().lower() for t in (args.tokens or os.getenv('TOKENS','near')).split(',') if t.strip()]
    webhook=args.webhook_url or os.getenv('WEBHOOK_URL','')
    state_path=args.state or os.getenv('STATE_FILE','./price_state.json')
    threshold=float(args.threshold or os.getenv('ALERT_THRESHOLD_PERCENT','5'))
    state=load_state(state_path)
    prices=fetch_prices(tokens)
    alerts=analyze_and_alert(prices, state, threshold, webhook)
    summary=maybe_daily_summary(state, webhook) if args.daily_summary else None
    save_state(state_path, state)
    print(json.dumps({'observed_at': now_iso(), 'prices': prices, 'alerts': alerts, 'daily_summary': summary}, indent=2))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--tokens', default=None, help='Comma-separated CoinGecko ids, default: near')
    ap.add_argument('--webhook-url', default=None, help='Discord/Telegram-compatible webhook URL')
    ap.add_argument('--state', default=None, help='Path to JSON state file')
    ap.add_argument('--threshold', type=float, default=None, help='Alert threshold percent over ~1h')
    ap.add_argument('--env', default='.env')
    ap.add_argument('--daily-summary', action='store_true')
    ap.add_argument('--loop', action='store_true')
    ap.add_argument('--interval', type=int, default=300)
    args=ap.parse_args()
    if args.loop:
        while True:
            try: run_once(args)
            except Exception as e: print(json.dumps({'error':repr(e), 'observed_at':now_iso()}))
            time.sleep(args.interval)
    else:
        run_once(args)
if __name__ == '__main__': main()
