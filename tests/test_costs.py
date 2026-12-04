"""LLM costs are recorded, budgeted, and subtracted from P&L."""
from types import SimpleNamespace

from libs.llm import ClaudeAgent, MarketView, Portfolio
from libs.llm.costs import budget_exhausted, cost_usd, make_usage, record_usage, spend_usd

MARKETS = [MarketView("BTC/USDT", 100_000.0), MarketView("ETH/USDT", 3_000.0)]
PORTFOLIO = Portfolio(cash=25.0, capital=25.0)


def test_cost_per_call():
    # Haiku 5.5: $0.10 in / $0.50 out per 1M tokens.
    assert cost_usd("claude-haiku-5-5", 1_000_000, 0) == 0.10
    assert abs(cost_usd("claude-haiku-5-5", 300, 300) - 0.00018) < 1e-9


def test_unknown_model_is_priced_expensive():
    assert cost_usd("some-new-model", 1_000_000, 0) >= cost_usd("claude-opus-5-5", 1_000_000, 0)


def test_spend_and_budget(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    record_usage([make_usage("claude", "claude-sonnet-5-5", 1_000_000, 0)], tmp_path)
    assert spend_usd("claude", data_dir=tmp_path) == 2.0
    assert spend_usd("grok", data_dir=tmp_path) == 0.0
    assert budget_exhausted("claude", 2.0, tmp_path)
    assert not budget_exhausted("claude", 3.0, tmp_path)


class FakeClient:
    """Stands in for anthropic.Anthropic(); returns canned JSON answers."""

    def __init__(self, answers, stop_reason="end_turn"):
        self.answers = list(answers)
        self.calls = []
        self.stop_reason = stop_reason
        self.messages = SimpleNamespace(create=self._create)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **params):
        self.calls.append(params)
        return SimpleNamespace(
            model=params["model"], stop_reason=self.stop_reason,
            usage=SimpleNamespace(input_tokens=400, output_tokens=200),
            content=[SimpleNamespace(type="text", text=self.answers.pop(0))],
        )


HOLD = '{"decisions": [{"action": "hold", "symbol": "BTC/USDT", "amount_pct": 0, "reason": "x", "confidence": 0.3}]}'
BUY = '{"decisions": [{"action": "buy", "symbol": "BTC/USDT", "amount_pct": 10, "reason": "x", "confidence": 0.8}]}'


def test_budget_reached_means_no_call(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("MONTHLY_LLM_BUDGET_USD", "1")
    record_usage([make_usage("claude", "claude-sonnet-5-5", 1_000_000, 0)], tmp_path)
    client = FakeClient([BUY])
    result = ClaudeAgent(client=client).decide_batch(MARKETS, PORTFOLIO)
    assert client.calls == []
    assert all(d.action == "hold" for d in result.decisions)
    assert "budget" in result.decisions[0].reason


def test_screen_hold_means_one_cheap_call(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    client = FakeClient([HOLD])
    result = ClaudeAgent(client=client).decide_batch(MARKETS, PORTFOLIO)
    assert [c["model"] for c in client.calls] == ["claude-haiku-5-5"]
    assert client.calls[0]["thinking"] == {"type": "disabled"}
    assert result.decisions[0].action == "hold"
    assert len(result.usage) == 1


def test_screen_trade_is_confirmed_by_stronger_model(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    client = FakeClient([BUY, HOLD])  # screen wants to buy, confirm says hold
    result = ClaudeAgent(client=client).decide_batch(MARKETS, PORTFOLIO)
    assert [c["model"] for c in client.calls] == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    assert client.calls[1]["fallbacks"] == "default"
    assert result.decisions[0].action == "hold"  # the confirm model decides
    assert [u.purpose for u in result.usage] == ["screen", "confirm"]


def test_refusal_means_hold(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    result = ClaudeAgent(client=FakeClient([BUY], stop_reason="refusal")).decide_batch(MARKETS, PORTFOLIO)
    assert all(d.action == "hold" for d in result.decisions)
    assert len(result.usage) == 1  # the declined call is still paid for


def test_no_key_means_no_call():
    result = ClaudeAgent().decide_batch(MARKETS, PORTFOLIO)
    assert all(d.action == "hold" for d in result.decisions)
    assert result.usage == []
