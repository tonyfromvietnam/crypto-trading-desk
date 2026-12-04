"""Brain: ask every agent for decisions, but only call LLMs when it is worth it.

Each run (every BRAIN_INTERVAL_SECS, default 15 min):
  1. Read current prices + recent history (written by ingest).
  2. Decide whether LLM agents should be asked at all (free check):
       - never more often than MIN_CALL_GAP_MINUTES (default 60), and
       - only if some price moved >= SIGNAL_MOVE_PCT (default 3%) since the
         last LLM decision, or MAX_SILENCE_HOURS (default 24) have passed.
     The same trigger applies to every LLM agent, so the comparison is fair.
  3. The baseline (DCA) agent runs every time — it costs nothing.
  4. Record LLM costs, write data/decisions.json with a new batch_id.
     The executor runs each batch exactly once.

It never trades — the executor decides whether a decision becomes a trade.

Run:  python -m apps.brain.main [--once] [--force]
"""
from __future__ import annotations

import argparse
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from libs.config import LLM_AGENTS, settings
from libs.llm import MarketView, Portfolio, make_agents
from libs.llm.costs import record_usage
from libs.store import DATA_DIR, agent_from_dict, load_state, read_json, read_jsonl, write_json


def load_prices(data_dir: Path) -> dict:
    prices = read_json(data_dir / "prices.json", None)
    if prices:
        return prices
    from apps.ingest.main import sample_prices  # brain works standalone

    return sample_prices()


def recent_prices(data_dir: Path, symbol: str, n: int = 24) -> list[float]:
    out = [float(r["prices"][symbol]) for r in read_jsonl(data_dir / "price_history.jsonl")
           if symbol in r.get("prices", {})]
    return out[-n:]


def should_call_llm(now: datetime, prices: dict[str, float], last: dict) -> tuple[bool, str]:
    """Free check: is anything happening that is worth paying an LLM for?"""
    cfg = settings()
    last_ts = last.get("last_llm_call_at")
    if not last_ts:
        return True, "first run"
    elapsed = now - datetime.fromisoformat(last_ts)
    if elapsed < timedelta(minutes=cfg.min_call_gap_minutes):
        return False, f"last call {elapsed.total_seconds() / 60:.0f} min ago (< {cfg.min_call_gap_minutes:g})"
    last_prices = last.get("last_llm_prices", {})
    for symbol, price in prices.items():
        ref = last_prices.get(symbol)
        if ref and abs(price - ref) / ref * 100 >= cfg.signal_move_pct:
            return True, f"{symbol} moved {(price - ref) / ref * 100:+.1f}% since last call"
    if elapsed >= timedelta(hours=cfg.max_silence_hours):
        return True, f"no call for {cfg.max_silence_hours:g}h"
    return False, f"no move >= {cfg.signal_move_pct:g}% since last call"


def run_once(data_dir: Path = DATA_DIR, agents: dict | None = None,
             now: datetime | None = None, force: bool = False) -> dict:
    now = now or datetime.now(timezone.utc)
    agents = agents or make_agents()
    cfg = settings()
    raw_prices = load_prices(data_dir)
    prices = {s: float(i["price"]) for s, i in raw_prices.items()}
    brain_state = read_json(data_dir / "brain_state.json", {})
    call_llm, why = should_call_llm(now, prices, brain_state)
    call_llm = call_llm or force
    print(f"LLM call: {'yes' if call_llm else 'no'} ({'forced' if force else why})")

    last_prices = brain_state.get("last_llm_prices", {})
    markets = [
        MarketView(
            symbol=s, price=p,
            change_24h_pct=float(raw_prices[s].get("change_24h_pct", 0.0)),
            change_since_last_call_pct=((p - last_prices[s]) / last_prices[s] * 100) if last_prices.get(s) else 0.0,
            recent_prices=recent_prices(data_dir, s),
        )
        for s, p in prices.items()
    ]

    state = load_state(data_dir)
    records, usage = [], []
    for name, agent in agents.items():
        if name in LLM_AGENTS and not call_llm:
            continue
        a = agent_from_dict(name, state["agents"].get(name, {}), cfg.agent_capital_usdt)
        portfolio = Portfolio(cash=a.cash, capital=a.capital, holdings=a.holdings,
                              entry_prices=a.entry_prices, last_buy_at=a.last_buy_at)
        result = agent.decide_batch(markets, portfolio)
        usage += result.usage
        for d in result.decisions:
            records.append({
                "agent": name, "action": d.action, "symbol": d.symbol,
                "amount_pct": d.amount_pct, "reason": d.reason, "confidence": d.confidence,
                "price": prices.get(d.symbol), "sources": result.sources,
            })
    record_usage(usage, data_dir)
    for u in usage:
        print(f"  {u.agent} {u.purpose} {u.model}: {u.input_tokens}+{u.output_tokens} tok, ${u.cost_usd:.5f}")

    if call_llm:
        write_json(data_dir / "brain_state.json",
                   {"last_llm_call_at": now.isoformat(), "last_llm_prices": prices, "reason": why})

    batch = {"batch_id": uuid.uuid4().hex, "created_at": now.isoformat(),
             "llm_called": call_llm, "decisions": records}
    write_json(data_dir / "decisions.json", batch)
    for r in records:
        if r["action"] != "hold":
            print(f"  {r['agent']}: {r['action']} {r['symbol']} {r['amount_pct']}% — {r['reason']}")
    return batch


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--force", action="store_true", help="call LLMs even without a signal")
    args = parser.parse_args()
    interval = int(os.environ.get("BRAIN_INTERVAL_SECS", "900"))
    while True:
        run_once(force=args.force)
        if args.once:
            break
        time.sleep(interval)


if __name__ == "__main__":
    main()
