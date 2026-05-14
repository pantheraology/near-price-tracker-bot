# NEAR Price Tracker Bot

Minimal Python bot that tracks NEAR/USD price, alerts when price moves more than 5% in roughly one hour, and sends a daily high/low/current summary.

## Features

- CoinGecko free API provider
- Tracks NEAR by default; can track multiple CoinGecko token IDs
- 5% / 1h movement alert logic
- Daily summary: high, low, current, % change
- Discord-compatible webhook JSON payloads (`{"content":"..."}`)
- Telegram can be used through any webhook bridge or small adapter
- Cron-friendly: one invocation updates state and exits
- Loop mode for simple long-running deployment

## Quick start

```bash
python3 near_price_tracker.py --tokens near --daily-summary
```

With webhook alerts:

```bash
cp .env.example .env
# edit WEBHOOK_URL
python3 near_price_tracker.py --daily-summary
```

## .env

```env
TOKENS=near
ALERT_THRESHOLD_PERCENT=5
WEBHOOK_URL=https://discord.com/api/webhooks/...
STATE_FILE=./price_state.json
```

## Cron example

Run every 10 minutes:

```cron
*/10 * * * * cd /opt/near-price-tracker && /usr/bin/python3 near_price_tracker.py --daily-summary >> tracker.log 2>&1
```

## Architecture

1. Fetch current token prices from CoinGecko.
2. Persist timestamped samples in `price_state.json`.
3. Compare latest price to the nearest sample at least one hour old.
4. Send alert if absolute percentage move exceeds threshold.
5. Once per UTC day, compute high/low/current/change from today's samples and send summary.

## Extending to more tokens

Use CoinGecko IDs:

```bash
python3 near_price_tracker.py --tokens near,solana,bitcoin,ethereum --daily-summary
```

## Files

- `near_price_tracker.py` — bot source
- `.env.example` — configuration example
- `systemd/near-price-tracker.service` — optional loop-mode service

## License

MIT
