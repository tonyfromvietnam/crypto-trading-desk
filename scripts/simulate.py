"""Short paper-trading simulation — no keys, no network, no real trades.

A demo of the risk filter and fee maths, NOT an agent comparison: all
four "agents" here use the same simple rule (buy on a >2% dip, sell on
a >3% rise) on random prices. Real comparisons come from the running
desk (ingest -> brain -> executor) and the dashboard.

Run:  python -m scripts.simulate
"""
from __future__ import annotations

import random

from libs.exchange import PaperExchange
from libs.risk import AgentState, Decision, MarketInfo, check_decision

AGENTS = ["claude", "grok", "chatgpt", "baseline"]


def main() -> None:
    rng = random.Random(7)
    exchange = PaperExchange()
    states = {name: AgentState(agent=name) for name in AGENTS}
    prices = {"BTC/USDT": 97000.0, "ETH/USDT": 3400.0, "SOL/USDT": 210.0}
    print("Day  Agent      Action  Symbol    Price      Capital")
    for day in range(1, 6):
        for name, state in states.items():
            # Simple demo rule, standing in for an LLM decision.
            symbol = "BTC/USDT"
            change = rng.uniform(-4.0, 4.0)
            prices[symbol] *= 1 + change / 100
            if change < -2:
                decision = Decision("buy", symbol, 20, "dip >2%", 0.7)
            elif change > 3:
                decision = Decision("sell", symbol, 50, "rise >3%", 0.7)
            else:
                decision = Decision("hold", symbol, 0, "no signal", 0.4)
            market = MarketInfo(symbol, prices[symbol], change_24h_pct=change)
            allowed, reason = check_decision(decision, market, state)
            if not allowed:
                print(f"{day:<4} {name:<10} REJECTED {reason}")
                continue
            if decision.action == "buy":
                exchange.buy(state, symbol, prices[symbol], decision.amount_pct)
            elif decision.action == "sell":
                exchange.sell(state, symbol, prices[symbol], decision.amount_pct)
            state.capital = exchange.portfolio_value(state, prices)
            state.peak_capital = max(state.peak_capital, state.capital)
            state.trades_today = 0  # new day in the simulation loop below
            print(f"{day:<4} {name:<10} {decision.action:<7} {symbol:<9} "
                  f"£{prices[symbol]:>9,.0f}  £{state.capital:.2f}")
        # Reset daily trade counts at the end of each simulated day.
        for state in states.values():
            state.trades_today = 0
    print("\nFinal (paper, £25 start each):")
    for name, state in states.items():
        print(f"  {name:<10} £{state.capital:.2f}  "
              f"P&L {state.capital - 25:+.2f}  drawdown {state.drawdown_pct:.1f}%  "
              f"trades {len([t for t in exchange.trades if t.agent == name])}")


if __name__ == "__main__":
    main()
