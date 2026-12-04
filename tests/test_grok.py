"""Grok agent: X search request shape, exact cost from xAI, sources logged, errors -> hold."""
import json
from datetime import date
from types import SimpleNamespace

from apps.brain.main import run_once as brain_run
from apps.executor.main import run_once as exec_run
from libs.llm import GrokAgent, MarketView, Portfolio
from libs.llm.costs import make_usage, record_usage, spend_usd
from libs.store import read_jsonl

from .helpers import write_prices

MARKETS = [MarketView("BTC/USDT", 100_000.0), MarketView("ETH/USDT", 3_000.0)]
PORTFOLIO = Portfolio(cash=25.0, capital=25.0)

ANSWER = {
    "decisions": [
        {"action": "buy", "symbol": "BTC/USDT", "amount_pct": 10, "reason": "ETF inflows", "confidence": 0.8},
        {"action": "hold", "symbol": "ETH/USDT", "amount_pct": 0, "reason": "nothing new", "confidence": 0.4},
    ],
    "x_signals": [{"handle": "somefund", "summary": "large BTC buy", "url": "https://x.com/somefund/status/1"}],
}


def xai_response(answer=ANSWER, status="completed", ticks=25_000_000):
    return {
        "model": "grok-4.7", "status": status,
        "output": [
            {"type": "x_search_call", "status": "completed"},
            {"type": "message", "role": "assistant",
             "content": [{"type": "output_text", "text": json.dumps(answer), "annotations": []}]},
        ],
        "usage": {"input_tokens": 3000, "output_tokens": 400, "cost_in_usd_ticks": ticks,
                  "server_side_tool_usage_details": {"x_search_calls": 2, "x_posts_fetched": 30}},
    }


class FakeSession:
    def __init__(self, body=None, status_code=200):
        self.body = body if body is not None else xai_response()
        self.status_code = status_code
        self.requests = []

    def post(self, url, json=None, headers=None, timeout=None):
        self.requests.append({"url": url, "json": json, "headers": headers})
        return SimpleNamespace(status_code=self.status_code, text=str(self.body), json=lambda: self.body)


def test_no_key_means_no_call():
    result = GrokAgent().decide_batch(MARKETS, PORTFOLIO)
    assert all(d.action == "hold" for d in result.decisions) and result.usage == []


def test_request_uses_x_search_with_limits(monkeypatch):
    monkeypatch.setenv("GROK_X_HANDLES", "@whale_one, whale_two")
    monkeypatch.setenv("GROK_LOOKBACK_DAYS", "2")
    body = GrokAgent().build_request(MARKETS, PORTFOLIO, today=date(2026, 12, 4))
    tool = body["tools"][0]
    assert tool == {"type": "x_search", "from_date": "2026-12-02", "to_date": "2026-12-05",
                    "allowed_x_handles": ["whale_one", "whale_two"]}
    assert body["max_turns"] == 2
    assert body["text"]["format"]["type"] == "json_schema"
    assert "@whale_one" in body["input"][0]["content"]


def test_handles_capped_at_20(monkeypatch):
    monkeypatch.setenv("GROK_X_HANDLES", ",".join(f"h{i}" for i in range(30)))
    tool = GrokAgent().build_request(MARKETS, PORTFOLIO)["tools"][0]
    assert len(tool["allowed_x_handles"]) == 20


def test_decisions_sources_and_exact_cost(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    session = FakeSession()
    result = GrokAgent(session=session).decide_batch(MARKETS, PORTFOLIO)
    assert [d.action for d in result.decisions] == ["buy", "hold"]
    assert result.sources and "x:@somefund" in result.sources[0]
    # 25,000,000 ticks = 0.25 cents = $0.0025, as reported by xAI.
    assert result.usage[0].cost_usd == 0.0025
    assert "posts 30" in result.usage[0].purpose
    assert session.requests[0]["url"] == "https://api.x.ai/v1/responses"


def test_http_error_means_hold_without_charge(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    result = GrokAgent(session=FakeSession({"error": "bad key"}, 401)).decide_batch(MARKETS, PORTFOLIO)
    assert all(d.action == "hold" for d in result.decisions)
    assert "401" in result.decisions[0].reason


def test_incomplete_response_means_hold_but_is_charged(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    result = GrokAgent(session=FakeSession(xai_response(status="incomplete"))).decide_batch(MARKETS, PORTFOLIO)
    assert all(d.action == "hold" for d in result.decisions)
    assert result.usage[0].cost_usd == 0.0025


def test_refusal_means_hold(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    body = xai_response()
    body["output"][1]["content"] = [{"type": "refusal", "refusal": "no"}]
    result = GrokAgent(session=FakeSession(body)).decide_batch(MARKETS, PORTFOLIO)
    assert all(d.action == "hold" for d in result.decisions)


def test_budget_reached_means_no_call(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("MONTHLY_LLM_BUDGET_USD", "1")
    spent = make_usage("grok", "grok-4.7", 0, 0)
    spent.cost_usd = 5.0
    record_usage([spent], tmp_path)
    session = FakeSession()
    result = GrokAgent(session=session).decide_batch(MARKETS, PORTFOLIO)
    assert session.requests == [] and "budget" in result.decisions[0].reason


def test_x_sources_reach_the_trade_log(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    write_prices(tmp_path, {"BTC/USDT": 100_000.0, "ETH/USDT": 3_000.0})
    brain_run(tmp_path, agents={"grok": GrokAgent(session=FakeSession())})
    exec_run(tmp_path)
    trades = list(read_jsonl(tmp_path / "trades.jsonl"))
    assert len(trades) == 1 and trades[0]["agent"] == "grok"
    assert "x:@somefund" in trades[0]["sources"][0]
    assert spend_usd("grok", data_dir=tmp_path) == 0.0025
