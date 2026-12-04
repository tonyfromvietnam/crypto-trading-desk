"""Brain: one Muse agent reads market data and returns a JSON decision.

Reads data/prices.json (written by ingest), asks the Muse agent
for each symbol, and writes data/decisions.json. It never trades —
the executor decides whether a decision becomes a trade.

Run:  python -m apps.brain.main [--once]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from libs.llm import ClaudeAgent
from libs.risk import Decision, MarketInfo

ROOT = Path(__file__).resolve().parents[2]
PRICES = ROOT / "data" / "prices.json"
OUT = ROOT / "data" / "decisions.json"


def load_prices() -> dict:
    if PRICES.exists():
        return json.loads(PRICES.read_text())
    # Fallback: use ingest's sample data so brain works standalone.
    from apps.ingest.main import sample_prices

    return sample_prices()


def run_once(agent: ClaudeAgent | None = None) -> list[dict]:
    agent = agent or ClaudeAgent()
    prices = load_prices()
    decisions = []
    for symbol, info in prices.items():
        market = MarketInfo(
            symbol=symbol,
            price=float(info["price"]),
            liquidity_usd=float(info.get("liquidity_usd", 1_000_000)),
            holders=int(info.get("holders", 10_000)),
            listed_age_hours=float(info.get("listed_age_hours", 720)),
            change_24h_pct=float(info.get("change_24h_pct", 0.0)),
        )
        try:
            decision = agent.decide(symbol, market.price, market.change_24h_pct, cash=25.0)
        except Exception as exc:  # LLM error -> hold, never trade blind
            print(f"{symbol}: agent error ({exc}), holding")
            decision = Decision("hold", symbol, 0, f"agent error: {exc}", 0.0)
        record = {
            "agent": agent.name,
            "action": decision.action,
            "symbol": decision.symbol,
            "amount_pct": decision.amount_pct,
            "reason": decision.reason,
            "confidence": decision.confidence,
            "price": market.price,
        }
        decisions.append(record)
        print(record)
    OUT.write_text(json.dumps(decisions, indent=2))
    return decisions


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    run_once()
    if not args.once:
        print("brain ran once; schedule it with cron / the compose service for 24/7 use")


if __name__ == "__main__":
    main()
