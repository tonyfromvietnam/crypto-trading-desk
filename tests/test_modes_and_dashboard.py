"""Real money needs two explicit switches; the dashboard nets out API costs."""
import pytest

from apps.dashboard.app import comparison_rows
from apps.executor.main import run_once
from libs.config import trading_mode
from libs.exchange import PaperExchange, live_trading_enabled, make_exchange
from libs.llm import parse_decisions
from libs.llm.costs import make_usage, record_usage

from .helpers import buy, write_batch, write_prices


def test_default_is_paper():
    assert trading_mode() == "paper"
    assert isinstance(make_exchange(), PaperExchange)


def test_live_needs_paper_trading_false(monkeypatch):
    monkeypatch.setenv("TRADING_MODE", "live")
    monkeypatch.setenv("EXCHANGE_API_KEY", "k")
    assert trading_mode() == "paper" and not live_trading_enabled()
    monkeypatch.setenv("PAPER_TRADING", "false")
    assert trading_mode() == "live" and live_trading_enabled()


def test_sandbox_without_key_refuses(monkeypatch):
    monkeypatch.setenv("TRADING_MODE", "sandbox")
    with pytest.raises(RuntimeError):
        make_exchange()


def test_parse_batch():
    ds = parse_decisions('{"decisions": [{"action": "BUY", "symbol": "btc/usdt", "amount_pct": 5, '
                         '"reason": "r", "confidence": 0.9}]}')
    assert (ds[0].action, ds[0].symbol) == ("buy", "BTC/USDT")
    with pytest.raises(ValueError):
        parse_decisions('{"action": "buy"}')


def test_dashboard_net_pnl_subtracts_api_cost(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    write_batch(tmp_path, "b1", [buy(pct=20)])
    run_once(tmp_path)
    record_usage([make_usage("claude", "claude-sonnet-5-5", 100_000, 0)], tmp_path)  # $0.20
    rows = {r["agent"]: r for r in comparison_rows(tmp_path)}
    claude = rows["claude"]
    assert claude["API cost (USD)"] == 0.2
    assert claude["NET P&L (USDT)"] == round(claude["trading P&L (USDT)"] - 0.2, 2)
    assert claude["trades"] == 1
    assert any(name.startswith("buy & hold") for name in rows)
