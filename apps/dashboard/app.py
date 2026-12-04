"""Dashboard: Streamlit view of paper-trading balances, P&L, drawdown.

Reads data/state.json (executor output) and data/prices.json.
With no state yet, it shows the £25/agent starting balances and
sample prices, so the dashboard works with no API keys.

Run:  streamlit run apps/dashboard/app.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "state.json"
PRICES = ROOT / "data" / "prices.json"
AGENTS = ["claude", "grok", "chatgpt", "baseline"]


def _load(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def main() -> None:
    import streamlit as st

    st.set_page_config(page_title="Crypto Trading Desk — paper trading", layout="wide")
    st.title("Crypto Trading Desk — paper trading only")
    st.caption("£25 per agent, £100 total test capital. Spot only, no leverage. No real trades.")

    state = _load(STATE, {})
    agents = state.get("agents", {})
    prices = _load(PRICES, {})

    cols = st.columns(len(AGENTS))
    for col, name in zip(cols, AGENTS):
        a = agents.get(name, {"starting_capital": 25.0, "capital": 25.0,
                              "cash": 25.0, "holdings": {}, "peak_capital": 25.0})
        start = float(a.get("starting_capital", 25.0))
        capital = float(a.get("capital", 25.0))
        pnl = capital - start
        peak = float(a.get("peak_capital", start))
        drawdown = (capital - peak) / peak * 100 if peak else 0.0
        col.metric(f"{name} — balance", f"£{capital:.2f}",
                   f"{pnl:+.2f} ({pnl / start * 100:+.1f}%)")
        col.write(f"Cash £{float(a.get('cash', 25.0)):.2f} · Drawdown {drawdown:.1f}%")
        col.write(f"Holdings: {a.get('holdings') or '—'}")

    st.subheader("Prices")
    if prices:
        st.table([{"symbol": s, "price": p["price"], "24h %": p.get("change_24h_pct"),
                   "source": p.get("source", "?")} for s, p in prices.items()])
    else:
        st.write("No prices yet — run `python -m apps.ingest.main --once`.")

    st.subheader("Recent trades (paper)")
    trades = state.get("trades", [])
    st.table(trades) if trades else st.write("No trades yet.")
    st.subheader("Rejected decisions")
    rejected = state.get("rejected", [])
    st.write("\n".join(f"- {r}" for r in rejected) if rejected else "None.")


if __name__ == "__main__":
    main()
