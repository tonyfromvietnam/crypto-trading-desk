"""Dashboard: the honest comparison — P&L after exchange fees AND API costs.

Reads data/state.json, trades.jsonl, rejected.jsonl, llm_costs.jsonl,
prices.json. Works with no API keys (shows starting balances).

Run:  streamlit run apps/dashboard/app.py
"""
from __future__ import annotations

import os
import sys
from collections import defaultdict
from pathlib import Path

# `streamlit run` does not put the repo root on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from libs.config import AGENTS, settings  # noqa: E402
from libs.llm.costs import current_month, spend_usd
from libs.risk.rules import FEE_RATE
from libs.store import DATA_DIR, agent_from_dict, load_state, read_json, read_jsonl


def comparison_rows(data_dir=DATA_DIR) -> list[dict]:
    """One row per agent. Pure function, so it can be tested without Streamlit."""
    cfg = settings()
    state = load_state(data_dir)
    prices = {s: float(p["price"]) for s, p in read_json(data_dir / "prices.json", {}).items()}
    trades = list(read_jsonl(data_dir / "trades.jsonl"))
    fees, counts = defaultdict(float), defaultdict(int)
    for t in trades:
        fees[t["agent"]] += float(t.get("fee", 0))
        counts[t["agent"]] += 1
    rows = []
    for name in sorted(set(AGENTS) | set(state["agents"])):
        a = agent_from_dict(name, state["agents"].get(name, {}), cfg.agent_capital_usdt)
        value = a.cash + sum(u * prices.get(s, a.entry_prices.get(s, 0.0)) for s, u in a.holdings.items())
        trading_pnl = value - a.starting_capital
        api_cost = spend_usd(name, data_dir=data_dir)
        net = trading_pnl - api_cost
        peak = max(a.peak_capital, value)
        rows.append({
            "agent": name,
            "value (USDT)": round(value, 2),
            "value (£)": round(cfg.to_gbp(value), 2),
            "trading P&L (USDT)": round(trading_pnl, 2),
            "exchange fees (USDT)": round(fees[name], 4),
            "API cost (USD)": round(api_cost, 4),
            "NET P&L (USDT)": round(net, 2),
            "NET %": round(net / a.starting_capital * 100, 2) if a.starting_capital else 0.0,
            "drawdown %": round((value - peak) / peak * 100, 2) if peak else 0.0,
            "trades": counts[name],
        })
    bench = state.get("benchmark") or {}
    price_now = prices.get(bench.get("symbol", ""))
    if bench.get("start_price") and price_now:
        start = cfg.agent_capital_usdt
        value = start * (1 - FEE_RATE) * price_now / float(bench["start_price"])
        rows.append({
            "agent": f"buy & hold {bench['symbol']} (reference, not traded)",
            "value (USDT)": round(value, 2), "value (£)": round(cfg.to_gbp(value), 2),
            "trading P&L (USDT)": round(value - start, 2), "exchange fees (USDT)": round(start * FEE_RATE, 4),
            "API cost (USD)": 0.0, "NET P&L (USDT)": round(value - start, 2),
            "NET %": round((value - start) / start * 100, 2), "drawdown %": None, "trades": 1,
        })
    return rows


def main() -> None:
    import streamlit as st

    cfg = settings()
    state = load_state()
    st.set_page_config(page_title="Crypto Trading Desk", layout="wide")
    st.title("Crypto Trading Desk")
    mode = state.get("mode", "paper")
    st.caption(f"Mode: **{mode.upper()}** · £{cfg.agent_capital_gbp:g} per agent "
               f"(≈ {cfg.agent_capital_usdt:g} USDT at {cfg.usd_per_gbp:g} USD/£) · spot only, no leverage · "
               f"last update {state.get('updated_at') or '—'}")
    if mode == "live":
        st.error("LIVE MODE — real money.")

    st.subheader("Comparison — net of exchange fees and API costs")
    st.caption("The question: after all costs, does an AI agent beat the DCA baseline and plain buy & hold?")
    st.dataframe(comparison_rows(), use_container_width=True, hide_index=True)

    st.subheader(f"LLM spend this month ({current_month()})")
    month = current_month()
    spend = {name: f"${spend_usd(name, month, exclude_purpose='watch'):.4f} of ${cfg.budget_for(name):g}"
             for name in AGENTS if name != "baseline"}
    spend["grok X watcher"] = (f"${spend_usd('grok', month, purpose='watch'):.4f} of "
                               f"${float(os.environ.get('GROK_WATCH_BUDGET_USD', '3')):g}")
    st.write(spend)
    brain = read_json(DATA_DIR / "brain_state.json", {})
    st.caption(f"Last LLM decision: {brain.get('last_llm_call_at', '—')} ({brain.get('reason', '')}) · "
               f"last X watch: {brain.get('last_watch_at', '—')}"
               + (f" · pending X alert: {brain['pending_alert'].get('summary', '')}" if brain.get("pending_alert") else ""))

    st.subheader("Holdings")
    for name, a in state["agents"].items():
        if a.get("holdings"):
            st.write(f"**{name}**: " + ", ".join(
                f"{s} {u:.8g} @ avg {a.get('entry_prices', {}).get(s, 0):g}" for s, u in a["holdings"].items()))

    st.subheader("Prices")
    prices = read_json(DATA_DIR / "prices.json", {})
    if prices:
        st.table([{"symbol": s, "price": p["price"], "24h %": p.get("change_24h_pct"),
                   "source": p.get("source", "?")} for s, p in prices.items()])
    else:
        st.write("No prices yet — run `python -m apps.ingest.main --once`.")

    st.subheader("Recent trades")
    trades = list(read_jsonl(DATA_DIR / "trades.jsonl"))[-50:][::-1]
    st.dataframe(trades, use_container_width=True) if trades else st.write("No trades yet.")
    st.subheader("Recent rejected decisions")
    rejected = list(read_jsonl(DATA_DIR / "rejected.jsonl"))[-30:][::-1]
    st.dataframe(rejected, use_container_width=True) if rejected else st.write("None.")


if __name__ == "__main__":
    main()
