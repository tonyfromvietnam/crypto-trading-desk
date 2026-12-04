"""Unit tests for hard risk rules. These rules must never be bypassed."""
from libs.risk import (
    AgentState,
    Decision,
    MarketInfo,
    check_decision,
    kill_switch_active,
)

GOOD_MARKET = MarketInfo("BTC/USDT", 97000.0)


def _state(**kw):
    return AgentState(agent="claude", **kw)


def test_buy_within_limits_allowed():
    ok, _ = check_decision(Decision("buy", "BTC/USDT", 10, "test", 0.8), GOOD_MARKET, _state())
    assert ok


def test_trade_over_25pct_rejected():
    ok, reason = check_decision(Decision("buy", "BTC/USDT", 26, "test", 0.9), GOOD_MARKET, _state())
    assert not ok and "25" in reason


def test_max_3_trades_per_day():
    ok, _ = check_decision(Decision("buy", "BTC/USDT", 10, "test", 0.8), GOOD_MARKET, _state(trades_today=3))
    assert not ok


def test_daily_stop_halts_agent():
    ok, _ = check_decision(Decision("buy", "BTC/USDT", 10, "test", 0.8), GOOD_MARKET, _state(daily_pnl_pct=-21.0))
    assert not ok


def test_low_liquidity_rejected():
    market = MarketInfo("BTC/USDT", 97000.0, liquidity_usd=10_000)
    ok, _ = check_decision(Decision("buy", "BTC/USDT", 10, "test", 0.8), market, _state())
    assert not ok


def test_few_holders_rejected():
    market = MarketInfo("BTC/USDT", 97000.0, holders=10)
    ok, _ = check_decision(Decision("buy", "BTC/USDT", 10, "test", 0.8), market, _state())
    assert not ok


def test_newly_listed_rejected():
    market = MarketInfo("BTC/USDT", 97000.0, listed_age_hours=0.5)
    ok, _ = check_decision(Decision("buy", "BTC/USDT", 10, "test", 0.8), market, _state())
    assert not ok


def test_unknown_symbol_rejected():
    ok, _ = check_decision(Decision("buy", "DOGE/USDT", 10, "test", 0.8), GOOD_MARKET, _state())
    assert not ok


def test_low_confidence_rejected():
    ok, _ = check_decision(Decision("buy", "BTC/USDT", 10, "test", 0.2), GOOD_MARKET, _state())
    assert not ok


def test_hold_always_allowed():
    ok, _ = check_decision(Decision("hold", "BTC/USDT", 0, "unsure", 0.0), GOOD_MARKET, _state())
    assert ok


def test_kill_switch(monkeypatch, tmp_path):
    # Kill switch via env flag, not just the file.
    monkeypatch.setenv("KILL_SWITCH", "true")
    assert kill_switch_active()
