"""Paper-trading exchange: no real money, no real orders.

This is the default mode, and the only one used in tests, simulation
and the dashboard demo. It tracks cash, holdings, average entry price
(for the stop-loss), fees and trades per agent.
"""
from __future__ import annotations

from libs.risk import AgentState, Trade, fee_for_trade

DUST = 1e-12  # units below this count as an empty position


def apply_buy(state: AgentState, symbol: str, units: float, price: float,
              notional: float, fee: float) -> None:
    """Book a filled buy. Entry price includes the fee, so break-even is honest."""
    held = state.holdings.get(symbol, 0.0)
    old_cost = held * state.entry_prices.get(symbol, 0.0)
    state.cash -= notional
    state.holdings[symbol] = held + units
    state.entry_prices[symbol] = (old_cost + notional) / state.holdings[symbol]
    state.trades_today += 1


def apply_sell(state: AgentState, symbol: str, units: float, notional: float, fee: float) -> None:
    state.cash += notional - fee
    remaining = state.holdings.get(symbol, 0.0) - units
    if remaining <= DUST:
        state.holdings.pop(symbol, None)
        state.entry_prices.pop(symbol, None)
    else:
        state.holdings[symbol] = remaining
    state.trades_today += 1


class PaperExchange:
    mode = "paper"

    def __init__(self, fee_rate: float = 0.001) -> None:
        self.fee_rate = fee_rate
        self.trades: list[Trade] = []

    def buy(self, state: AgentState, symbol: str, price: float, amount_pct: float) -> Trade | None:
        notional = min(state.capital * amount_pct / 100.0, state.cash)
        if notional <= 0 or price <= 0:
            return None
        fee = fee_for_trade(notional, self.fee_rate)
        units = (notional - fee) / price
        apply_buy(state, symbol, units, price, notional, fee)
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
        apply_sell(state, symbol, units, notional, fee)
        trade = Trade(state.agent, symbol, "sell", units, price, notional, fee)
        self.trades.append(trade)
        return trade

    def portfolio_value(self, state: AgentState, prices: dict[str, float]) -> float:
        value = state.cash
        for symbol, units in state.holdings.items():
            value += units * prices.get(symbol, 0.0)
        return round(value, 4)
