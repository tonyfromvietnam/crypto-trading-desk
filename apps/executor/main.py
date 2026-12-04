"""Executor: apply hard risk rules, then paper-trade only.

Reads data/decisions.json (written by brain), checks every decision
with libs.risk.check_decision, and executes allowed buys/sells on
PaperExchange. Rejected decisions are logged, never shrunk silently.

Run:  python -m apps.executor.main [--once]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from libs.exchange import PaperExchange
from libs.risk import AgentState, Decision, MarketInfo, check_decision, kill_switch_active

ROOT = Path(__file__).resolve().parents[2]
DECISIONS = ROOT / "data" / "decisions.json"
PRICES = ROOT / "data" / "prices.json"
STATE = ROOT / "data" / "state.json"


def load_json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def run_once() -> dict:
    if kill_switch_active():
        print("KILL SWITCH ACTIVE — no trades executed")
        return {"executed": [], "rejected": ["kill switch active"]}

    prices = load_json(PRICES, {})
    decisions = load_json(DECISIONS, [])
    state_data = load_json(STATE, {})
    exchange = PaperExchange()

    executed, rejected = [], []
    for raw in decisions:
        decision = Decision(
            action=raw["action"], symbol=raw["symbol"],
            amount_pct=float(raw.get("amount_pct", 0)),
            reason=raw.get("reason", ""), confidence=float(raw.get("confidence", 0)),
        )
        info = prices.get(decision.symbol, {"price": 0, "liquidity_usd": 1_000_000,
                                            "holders": 10_000, "listed_age_hours": 720})
        market = MarketInfo(decision.symbol, float(info["price"]),
                            float(info.get("liquidity_usd", 1_000_000)),
                            int(info.get("holders", 10_000)),
                            float(info.get("listed_age_hours", 720)))
        agent_name = raw.get("agent", "claude")
        saved = state_data.get(agent_name, {})
        state = AgentState(agent=agent_name,
                           starting_capital=float(saved.get("starting_capital", 25.0)),
                           capital=float(saved.get("capital", 25.0)),
                           cash=float(saved.get("cash", 25.0)),
                           holdings={k: float(v) for k, v in saved.get("holdings", {}).items()},
                           trades_today=int(saved.get("trades_today", 0)),
                           daily_pnl_pct=float(saved.get("daily_pnl_pct", 0.0)),
                           peak_capital=float(saved.get("peak_capital", 25.0)))
        allowed, reason = check_decision(decision, market, state)
        if not allowed:
            rejected.append(f"{agent_name} {decision.symbol} {decision.action}: {reason}")
            print(f"REJECTED: {rejected[-1]}")
            continue
        if decision.action == "hold":
            continue
        trade = (exchange.buy(state, decision.symbol, market.price, decision.amount_pct)
                 if decision.action == "buy"
                 else exchange.sell(state, decision.symbol, market.price, decision.amount_pct))
        if trade is None:
            rejected.append(f"{agent_name} {decision.symbol}: no position/cash to {decision.action}")
            continue
        # Refresh capital / peak after the trade.
        state.capital = exchange.portfolio_value(state, {s: float(p["price"]) for s, p in prices.items()})
        state.peak_capital = max(state.peak_capital, state.capital)
        executed.append({"agent": agent_name, "symbol": trade.symbol, "side": trade.side,
                         "units": trade.units, "price": trade.price,
                         "notional": trade.notional, "fee": trade.fee})
        state_data[agent_name] = {
            "starting_capital": state.starting_capital, "capital": state.capital,
            "cash": state.cash, "holdings": state.holdings,
            "trades_today": state.trades_today, "daily_pnl_pct": state.daily_pnl_pct,
            "peak_capital": state.peak_capital,
        }
        print(f"EXECUTED (paper): {executed[-1]}")
    STATE.write_text(json.dumps({"agents": state_data, "trades": executed, "rejected": rejected}, indent=2))
    return {"executed": executed, "rejected": rejected}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    run_once()
    if not args.once:
        print("executor ran once; schedule it after brain for 24/7 use")


if __name__ == "__main__":
    main()
