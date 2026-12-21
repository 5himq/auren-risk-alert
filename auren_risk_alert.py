#!/usr/bin/env python3
"""AUREN Risk Alert — GitHub Actions friendly external integration demo.

Zero-dependency Python 3. Scores a portfolio with the live AUREN API
(POST /risk), compares the result with the previous run's state file, and
sends a Discord webhook alert ONLY when the risk level changed or the score
moved by at least --delta points (default 10). Designed for scheduled runs
(cron / GitHub Actions) without spamming the channel every run.

Usage:
  python3 auren_risk_alert.py                     # live API, prints report
  python3 auren_risk_alert.py --mock              # offline demo data
  DISCORD_WEBHOOK_URL=https://... python3 auren_risk_alert.py

Exit code: 0 = no alert, 1 = alert fired, 2 = API unreachable.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("AUREN_API", "https://auren-api-8yrq.onrender.com")
DEFAULT_WEIGHTS = {"NVDA": 0.40, "MSFT": 0.30, "GOOGL": 0.15, "ETH-USD": 0.15}
MOCK_RISK = {
    "score": 85, "level": "High",
    "reasons": ["Concentrated in AI/tech names", "Crypto leg adds volatility"],
    "hits": [[25, "Single-sector concentration"], [18, "Crypto exposure"]],
}


def call_risk(weights, retries=4):
    """POST /risk with backoff for Render cold starts."""
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                API + "/risk", method="POST",
                data=json.dumps({"weights": weights}).encode(),
                headers={"content-type": "application/json",
                         "user-agent": "auren-risk-alert/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise ConnectionError(f"AUREN API unreachable: {last}")


def load_state(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def decide_alert(prev, cur, delta):
    if prev is None:
        return True, "first run (baseline)"
    if prev.get("level") != cur.get("level"):
        return True, f"level {prev.get('level')} -> {cur.get('level')}"
    if abs(cur.get("score", 0) - prev.get("score", 0)) >= delta:
        return True, f"score {prev.get('score')} -> {cur.get('score')}"
    return False, "no material change"


def format_message(weights, cur, reason):
    top = max(cur.get("hits", [[0, "-"]]), key=lambda h: h[0])
    lines = [
        f"**AUREN risk alert** ({reason})",
        f"Score: **{cur.get('score')}** ({cur.get('level')})",
        f"Top hit: {top[1]} (+{top[0]} pts)",
        "Weights: " + ", ".join(f"{k} {v:.0%}" for k, v in weights.items()),
    ]
    if cur.get("reasons"):
        lines.append("Reasons: " + "; ".join(str(r) for r in cur["reasons"][:3]))
    return "\n".join(lines)


def send_discord(webhook, content):
    req = urllib.request.Request(
        webhook, method="POST",
        data=json.dumps({"content": content}).encode(),
        headers={"content-type": "application/json",
                 "user-agent": "auren-risk-alert/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="offline demo data")
    ap.add_argument("--state", default="auren_state.json")
    ap.add_argument("--delta", type=int, default=10)
    ap.add_argument("--weights", help='JSON, e.g. \'{"SPY":0.6,"TLT":0.4}\'')
    args = ap.parse_args()

    weights = json.loads(args.weights) if args.weights else DEFAULT_WEIGHTS
    if args.mock:
        cur = dict(MOCK_RISK)
    else:
        try:
            cur = call_risk(weights)
        except ConnectionError as e:
            print(e, file=sys.stderr)
            return 2

    prev = load_state(args.state)
    fire, reason = decide_alert(prev, cur, args.delta)
    msg = format_message(weights, cur, reason)
    print(msg)
    print(f"Alert: {'YES' if fire else 'no'} ({reason})")

    if fire:
        webhook = os.environ.get("DISCORD_WEBHOOK_URL")
        if webhook:
            print(f"Discord webhook -> HTTP {send_discord(webhook, msg)}")
        else:
            print("(DISCORD_WEBHOOK_URL not set; alert printed only)")

    with open(args.state, "w") as f:
        json.dump({"score": cur.get("score"), "level": cur.get("level")}, f)
    return 1 if fire else 0


if __name__ == "__main__":
    sys.exit(main())
