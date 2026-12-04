"""Unit tests for fee calculation and paper trading.

Fees are why small, frequent trades lose money: at 0.1% per trade,
a £25 buy costs £0.025, and a round trip costs £0.05 before any profit.
"""
from libs.exchange import PaperExchange
from libs.risk import AgentState, fee_for_trade


def test_fee_is_0_1_percent():
    assert fee_for_trade(100.0) == 0.1
    assert fee_for_trade(25.0) == 0.025


def test_fee_is_zero_on_zero_notional():
    assert fee_for_trade(0.0) == 0.0


def test_paper_buy_reduces_cash_and_adds_holdings():
    ex = PaperExchange()
    state = AgentState(agent="claude", capital=25.0, cash=25.0)
    trade = ex.buy(state, "BTC/USDT", 100_000.0, 20.0)  # £5 notional
    assert trade is not None
    assert trade.notional == 5.0
    assert trade.fee == 0.005
    assert state.cash == 20.0
    assert state.holdings["BTC/USDT"] > 0
    assert state.trades_today == 1


def test_paper_sell_returns_cash_minus_fee():
    ex = PaperExchange()
    state = AgentState(agent="claude", capital=25.0, cash=25.0)
    ex.buy(state, "BTC/USDT", 100_000.0, 20.0)
    cash_after_buy = state.cash
    trade = ex.sell(state, "BTC/USDT", 100_000.0, 100.0)
    assert trade is not None
    assert state.cash > cash_after_buy
    assert "BTC/USDT" not in state.holdings  # closed positions are removed
    assert "BTC/USDT" not in state.entry_prices


def test_portfolio_value():
    ex = PaperExchange()
    state = AgentState(agent="claude", capital=25.0, cash=25.0)
    ex.buy(state, "BTC/USDT", 100_000.0, 20.0)
    value = ex.portfolio_value(state, {"BTC/USDT": 100_000.0})
    # £20 cash + ~£4.995 of BTC = ~£24.995 (one 0.1% fee paid)
    assert 24.9 < value < 25.0
