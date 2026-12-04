"""Paper-trading exchange: no real money, no real orders.

This is the default and only mode used in tests, simulation and
the dashboard demo. It tracks cash, holdings, fees and trades
in memory, per agent, starting from £25 each.
"""
from __future__ import annotations

from libs.risk import AgentState, Trade, fee_for_trade


class PaperExchange:
    def __init__(self, fee_rate: float = 0.001) -> None:
        self.fee_rate = fee_rate
        self.trades: list[Trade] = []

    def buy(self, state: AgentState, symbol: str, price: float, amount_pct: float) -> Trade | None:
        notional = state.capital * amount_pct / 100.0
        notional = min(notional, state.cash)
        if notional <= 0 or price <= 0:
            return None
        fee = fee_for_trade(notional, self.fee_rate)
        units = (notional - fee) / price
        state.cash -= notional
        state.holdings[symbol] = state.holdings.get(symbol, 0.0) + units
        state.trades_today += 1
        trade = Trade(state.agent, symbol, "buy", units, price, notional, fee)
        self.trades.append(trade)
        return trade

    def sell(self, state: AgentState, symbol: str, price: float, amount_pct: float) -> Trade | None:
        units_held = state.holdings.get(symbol, 0.0)
        if units_held <= 0 or price <= 0:
            return None
        # amount_pct is % of the holding for a sell.
        units = units_held * min(amount_pct, 100.0) / 100.0
        notional = units * price
        fee = fee_for_trade(notional, self.fee_rate)
        state.cash += notional - fee
        state.holdings[symbol] = units_held - units
        state.trades_today += 1
        trade = Trade(state.agent, symbol, "sell", units, price, notional, fee)
        self.trades.append(trade)
        return trade

    def portfolio_value(self, state: AgentState, prices: dict[str, float]) -> float:
        value = state.cash
        for symbol, units in state.holdings.items():
            value += units * prices.get(symbol, 0.0)
        return round(value, 4)
