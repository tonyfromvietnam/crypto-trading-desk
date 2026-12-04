"""Executor: apply hard risk rules, then trade (paper by default).

Each run (every EXECUTOR_INTERVAL_SECS, default 5 min):
  1. Kill switch on -> do nothing at all.
  2. Load every agent's saved state; start new agents with their budget.
  3. New day -> reset trade count and daily P&L reference.
  4. Revalue holdings at current prices (capital, peak, daily P&L).
  5. Stop-loss: sell any position down STOP_LOSS_PCT from its entry.
     A protective exit is not blocked by the daily trade limit.
  6. Run the latest decision batch from the brain — once only, never twice.
     Every decision goes through check_decision; rejections are logged.
  7. Save state atomically; append trades / rejections to history files.

Run:  python -m apps.executor.main [--once]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from libs.config import AGENTS, settings, trading_mode
from libs.exchange import make_exchange
from libs.risk import (
    Decision, MarketInfo, check_decision, kill_switch_active, mark_to_market, roll_day, stop_loss_hits,
)
from libs.risk.rules import STOP_LOSS_PCT
from libs.store import (
    DATA_DIR, agent_from_dict, agent_to_dict, append_jsonl, load_state, read_json, save_state,
)


def batch_id_of(batch) -> str:
    if isinstance(batch, dict) and batch.get("batch_id"):
        return str(batch["batch_id"])
    # Old format (a bare list): identify it by its content.
    return "legacy-" + hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()[:16]


def run_once(data_dir: Path = DATA_DIR, exchange=None, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    if kill_switch_active():
        print("KILL SWITCH ACTIVE — no trades executed")
        return {"executed": [], "rejected": ["kill switch active"], "skipped_batch": True}

    cfg = settings()
    exchange = exchange or make_exchange()
    mode = getattr(exchange, "mode", "paper")
    raw_prices = read_json(data_dir / "prices.json", {})
    prices = {s: float(p["price"]) for s, p in raw_prices.items()}
    state = load_state(data_dir)
    agents = {name: agent_from_dict(name, state["agents"].get(name, {}), cfg.agent_capital_usdt)
              for name in sorted(set(AGENTS) | set(state["agents"]))}

    # Benchmark: what pure buy-and-hold of the DCA coin from day one would be worth.
    if not state["benchmark"] and prices.get(cfg.dca_symbol):
        state["benchmark"] = {"symbol": cfg.dca_symbol, "start_price": prices[cfg.dca_symbol],
                              "start_at": now.isoformat()}

    executed, rejected = [], []

    def log_trade(trade, reason: str, sources: list | None = None) -> None:
        rec = {"ts": now.isoformat(), "mode": mode, "agent": trade.agent, "symbol": trade.symbol,
               "side": trade.side, "units": trade.units, "price": trade.price,
               "notional": trade.notional, "fee": trade.fee, "reason": reason,
               "sources": sources or []}  # e.g. the X posts Grok relied on
        executed.append(rec)
        append_jsonl(data_dir / "trades.jsonl", rec)
        print(f"EXECUTED ({mode}): {rec}")

    def log_reject(agent: str, text: str) -> None:
        rec = {"ts": now.isoformat(), "agent": agent, "reason": text}
        rejected.append(rec)
        append_jsonl(data_dir / "rejected.jsonl", rec)
        print(f"REJECTED: {agent} {text}")

    for a in agents.values():
        roll_day(a, now.date())
        mark_to_market(a, prices)
        for symbol in stop_loss_hits(a, prices):
            try:
                trade = exchange.sell(a, symbol, prices[symbol], 100.0)
            except Exception as exc:
                log_reject(a.agent, f"{symbol} stop-loss sell failed: {exc}")
                continue
            if trade:
                log_trade(trade, f"stop-loss {STOP_LOSS_PCT}% hit")
                mark_to_market(a, prices)

    batch = read_json(data_dir / "decisions.json", None)
    bid = batch_id_of(batch) if batch else None
    # No prices yet (e.g. right after start-up, before ingest's first run):
    # leave the batch for the next run instead of rejecting every decision.
    skipped = bid is None or bid in state["processed_batches"] or not prices
    if bid and not prices:
        print("no prices yet — decision batch kept for the next run")
    if not skipped:
        decisions = batch.get("decisions", []) if isinstance(batch, dict) else batch
        for raw in decisions:
            name = raw.get("agent", "claude")
            a = agents.get(name)
            if a is None:
                log_reject(name, "unknown agent")
                continue
            decision = Decision(action=str(raw.get("action", "hold")), symbol=str(raw.get("symbol", "")),
                                amount_pct=float(raw.get("amount_pct", 0)), reason=str(raw.get("reason", "")),
                                confidence=float(raw.get("confidence", 0))).normalised()
            if decision.action == "hold":
                continue
            info = raw_prices.get(decision.symbol)
            if not info:
                log_reject(name, f"{decision.symbol} {decision.action}: no current price")
                continue
            market = MarketInfo(decision.symbol, float(info["price"]),
                                float(info.get("liquidity_usd", 1_000_000)),
                                int(info.get("holders", 10_000)),
                                float(info.get("listed_age_hours", 720)))
            allowed, reason = check_decision(decision, market, a)
            if not allowed:
                log_reject(name, f"{decision.symbol} {decision.action}: {reason}")
                continue
            try:
                trade = (exchange.buy(a, decision.symbol, market.price, decision.amount_pct)
                         if decision.action == "buy"
                         else exchange.sell(a, decision.symbol, market.price, decision.amount_pct))
            except Exception as exc:  # exchange error (min order size, network...) -> no trade
                log_reject(name, f"{decision.symbol} {decision.action}: exchange error: {exc}")
                continue
            if trade is None:
                log_reject(name, f"{decision.symbol}: no position/cash to {decision.action}")
                continue
            if trade.side == "buy":
                a.last_buy_at = now.isoformat()
            log_trade(trade, decision.reason, raw.get("sources"))
            mark_to_market(a, prices)
        state["processed_batches"].append(bid)

    state["agents"] = {name: agent_to_dict(a) for name, a in agents.items()}
    state["mode"] = mode
    state["updated_at"] = now.isoformat()
    save_state(state, data_dir)
    return {"executed": executed, "rejected": rejected, "skipped_batch": skipped}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    print(f"trading mode: {trading_mode()}")
    interval = int(os.environ.get("EXECUTOR_INTERVAL_SECS", "300"))
    exchange = make_exchange()
    while True:
        run_once(exchange=exchange)
        if args.once:
            break
        time.sleep(interval)


if __name__ == "__main__":
    main()
