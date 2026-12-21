# AUREN Risk Alert

External, zero-dependency Python 3 integration demo for the
[AUREN API](https://github.com/Ayush441-python/AUREN) (`POST /risk`).

Unlike a one-shot scorer, this is built for **scheduled runs**: it keeps the
previous score/level in a small state file and sends a **Discord webhook
alert only when something materially changes** (risk level change, or score
movement of at least `--delta` points, default 10). No channel spam on every
cron tick.

## Run

```bash
python3 auren_risk_alert.py            # live API (https://auren-api-8yrq.onrender.com)
python3 auren_risk_alert.py --mock     # offline demo data, no network
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/... python3 auren_risk_alert.py
python3 auren_risk_alert.py --weights '{"SPY":0.6,"TLT":0.4}' --delta 5
```

Exit codes: `0` no alert, `1` alert fired, `2` API unreachable
(retries with backoff first, for Render cold starts).

## GitHub Actions

`.github/workflows/risk-alert.yml` runs it every 6 hours. Add a
`DISCORD_WEBHOOK_URL` repository secret to receive alerts; without it the
report is printed to the workflow log. The state file is cached between runs
so alerts fire on change only.

## Verified

Live run on 2026-12-21 against the production API
(weights NVDA 40% / MSFT 30% / GOOGL 15% / ETH-USD 15%):
score **65 (High)**, top hit "Largest holding is 40% (over 30%) (+20 pts)".
Second run with unchanged data correctly suppresses the alert (exit 0),
verified in `--mock` mode.
