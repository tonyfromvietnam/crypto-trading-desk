"""DCA baseline: buy on schedule, never sell, stop when fully invested."""
from datetime import datetime, timedelta, timezone

from libs.llm import BaselineAgent, MarketView, Portfolio

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
MARKETS = [MarketView("BTC/USDT", 100_000.0), MarketView("ETH/USDT", 3_000.0)]


def actions(portfolio, now=NOW):
    return {d.symbol: d.action for d in BaselineAgent(now=now).decide_batch(MARKETS, portfolio).decisions}


def test_first_buy_is_btc_only():
    assert actions(Portfolio(cash=25.0, capital=25.0)) == {"BTC/USDT": "buy", "ETH/USDT": "hold"}


def test_waits_for_the_interval():
    p = Portfolio(cash=18.75, capital=25.0, last_buy_at=(NOW - timedelta(days=3)).isoformat())
    assert actions(p)["BTC/USDT"] == "hold"
    p.last_buy_at = (NOW - timedelta(days=7)).isoformat()
    assert actions(p)["BTC/USDT"] == "buy"


def test_fully_invested_holds():
    p = Portfolio(cash=0.0, capital=25.0, last_buy_at=(NOW - timedelta(days=30)).isoformat())
    assert actions(p)["BTC/USDT"] == "hold"


def test_buy_size_stays_within_risk_limit():
    d = BaselineAgent(now=NOW).decide_batch(MARKETS, Portfolio(cash=10.0, capital=12.0)).decisions[0]
    assert d.amount_pct <= 25.0
