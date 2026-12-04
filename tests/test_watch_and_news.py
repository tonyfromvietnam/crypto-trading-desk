"""X watcher (A2 trigger) and Exa news: cost tracked, budgets separate, errors harmless."""
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from apps.brain.main import run_once
from libs.llm import ClaudeAgent, GrokAgent, MarketView, Portfolio
from libs.llm.base import BatchResult, hold_all
from libs.llm.costs import make_usage, record_usage, spend_usd
from libs.news.exa import fetch_news

from .helpers import write_prices
from .test_costs import HOLD, FakeClient

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def xai(body: dict, ticks=10_000_000):
    return {"model": "grok-4.7", "status": "completed",
            "output": [{"type": "message", "content": [{"type": "output_text", "text": json.dumps(body)}]}],
            "usage": {"input_tokens": 500, "output_tokens": 100, "cost_in_usd_ticks": ticks}}


ALERT = {"alert": True, "severity": 0.9, "summary": "Exchange hack, BTC withdrawals halted",
         "posts": [{"handle": "whale_alert", "summary": "huge outflow", "url": "https://x.com/whale_alert/status/9"}]}
QUIET = {"alert": False, "severity": 0.0, "summary": "nothing new", "posts": []}
DECIDE = {"decisions": [{"action": "hold", "symbol": "BTC/USDT", "amount_pct": 0, "reason": "wait",
                         "confidence": 0.3}], "x_signals": []}


class Session:
    """Fake HTTP session: returns queued bodies in order, records requests."""

    def __init__(self, *bodies, status=200):
        self.bodies, self.status, self.requests = list(bodies), status, []

    def post(self, url, json=None, headers=None, timeout=None):
        self.requests.append({"url": url, "json": json})
        body = self.bodies.pop(0)
        return SimpleNamespace(status_code=self.status, text=str(body), json=lambda: body)


class Spy:
    """An LLM agent that records what it was shown."""

    def __init__(self):
        self.contexts = []

    def decide_batch(self, markets, portfolio, extra_context=""):
        self.contexts.append(extra_context)
        return BatchResult(hold_all(markets, "spy"))


def quiet_state(tmp_path, minutes_ago=120, last_watch_minutes_ago=90):
    (tmp_path / "brain_state.json").write_text(json.dumps({
        "last_llm_call_at": (NOW - timedelta(minutes=minutes_ago)).isoformat(),
        "last_llm_prices": {"BTC/USDT": 100_000.0},
        "last_watch_at": (NOW - timedelta(minutes=last_watch_minutes_ago)).isoformat(),
    }))


# ---- watcher ---------------------------------------------------------------

def test_watcher_off_without_handles():
    assert not GrokAgent(session=Session()).watch_enabled()


def test_watch_request_is_limited_to_handles(monkeypatch):
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert,lookonchain")
    body = GrokAgent().build_watch_request(["BTC/USDT"], NOW - timedelta(hours=1), NOW)
    assert body["tools"][0]["allowed_x_handles"] == ["whale_alert", "lookonchain"]
    assert "11:00 UTC" in body["input"][0]["content"]


def test_alert_triggers_all_agents_but_only_grok_sees_posts(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert")
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})  # price unchanged: no price trigger
    quiet_state(tmp_path)
    grok_session = Session(xai(ALERT), xai(DECIDE))
    grok, claude = GrokAgent(session=grok_session), Spy()
    batch = run_once(tmp_path, agents={"grok": grok, "claude": claude}, now=NOW)
    assert batch["llm_called"]
    assert claude.contexts == [""]  # Claude was asked, but saw no X posts
    grok_prompt = grok_session.requests[1]["json"]["input"][0]["content"]
    assert "Exchange hack" in grok_prompt and "x.com/whale_alert" in grok_prompt
    state = json.loads((tmp_path / "brain_state.json").read_text())
    assert "pending_alert" not in state  # used up
    assert spend_usd("grok", data_dir=tmp_path, purpose="watch") == 0.001


def test_quiet_watch_does_not_trigger(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert")
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    quiet_state(tmp_path)
    claude = Spy()
    batch = run_once(tmp_path, agents={"grok": GrokAgent(session=Session(xai(QUIET))), "claude": claude}, now=NOW)
    assert not batch["llm_called"] and claude.contexts == []


def test_weak_alert_below_threshold_does_not_trigger(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert")
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    quiet_state(tmp_path)
    weak = dict(ALERT, severity=0.4)
    batch = run_once(tmp_path, agents={"grok": GrokAgent(session=Session(xai(weak)))}, now=NOW)
    assert not batch["llm_called"]


def test_alert_inside_min_gap_waits_for_next_run(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert")
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    quiet_state(tmp_path, minutes_ago=20)  # last LLM call 20 min ago (< 60)
    session = Session(xai(ALERT), xai(DECIDE))
    first = run_once(tmp_path, agents={"grok": GrokAgent(session=session)}, now=NOW)
    assert not first["llm_called"]
    assert "pending_alert" in json.loads((tmp_path / "brain_state.json").read_text())
    later = run_once(tmp_path, agents={"grok": GrokAgent(session=session)}, now=NOW + timedelta(minutes=45))
    assert later["llm_called"]  # no new watch yet (45 < 60 min), the pending alert is used


def test_watch_runs_at_most_every_watch_interval(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert")
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    quiet_state(tmp_path, last_watch_minutes_ago=30)
    session = Session()
    run_once(tmp_path, agents={"grok": GrokAgent(session=session)}, now=NOW)
    assert session.requests == []


def test_watch_budget_is_separate(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert")
    monkeypatch.setenv("GROK_WATCH_BUDGET_USD", "1")
    spent = make_usage("grok", "grok-4.7", 0, 0, "watch")
    spent.cost_usd = 1.0
    record_usage([spent], tmp_path)
    grok = GrokAgent(session=Session(xai(DECIDE)))
    w = grok.watch(["BTC/USDT"], NOW - timedelta(hours=1), NOW)
    assert not w.alert and "watch budget" in w.error
    # ...but the decision budget is untouched by watch spending:
    result = grok.decide_batch([MarketView("BTC/USDT", 100_000.0)], Portfolio(25, 25))
    assert result.usage and result.decisions[0].reason == "wait"


def test_watch_error_never_alerts(monkeypatch):
    monkeypatch.setenv("GROK_X_HANDLES", "whale_alert")
    w = GrokAgent(session=Session({"error": "x"}, status=500)).watch(["BTC/USDT"], NOW, NOW)
    assert not w.alert and "500" in w.error


# ---- Exa news ----------------------------------------------------------------

EXA = {"results": [{"title": "ETF inflows jump", "url": "https://news.example/etf", "publishedDate": "2026-12-04",
                    "highlights": ["Record inflows into spot bitcoin ETFs."]}],
       "costDollars": {"total": 0.007}}


def test_news_off_without_key():
    assert fetch_news(["BTC/USDT"], "claude").context == ""


def test_news_request_and_cost():
    session = Session(EXA)
    news = fetch_news(["BTC/USDT", "ETH/USDT"], "claude", session=session, now=NOW)
    body = session.requests[0]["json"]
    assert body["category"] == "news" and body["startPublishedDate"].startswith("2026-12-03T12:00")
    assert "Bitcoin" in body["query"] and "Ethereum" in body["query"]
    assert "ETF inflows jump" in news.context and news.sources == ["news:https://news.example/etf"]
    assert news.usage[0].cost_usd == 0.007 and news.usage[0].agent == "claude"


def test_news_error_does_not_block_decision(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    client = FakeClient([HOLD])
    agent = ClaudeAgent(client=client, news_session=Session({"error": "x"}, status=500))
    result = agent.decide_batch([MarketView("BTC/USDT", 100_000.0)], Portfolio(25, 25))
    assert len(client.calls) == 1 and any("news-error" in s for s in result.sources)


def test_claude_sees_news_and_pays_for_it(tmp_path, monkeypatch):
    monkeypatch.setattr("libs.store.DATA_DIR", tmp_path)
    client = FakeClient([HOLD])
    result = ClaudeAgent(client=client, news_session=Session(EXA)).decide_batch(
        [MarketView("BTC/USDT", 100_000.0)], Portfolio(25, 25))
    assert "ETF inflows jump" in client.calls[0]["messages"][0]["content"]
    assert [u.purpose for u in result.usage] == ["news", "screen"]


def test_per_agent_budget_override(monkeypatch):
    from libs.config import settings
    monkeypatch.setenv("CLAUDE_MONTHLY_BUDGET_USD", "5")
    assert settings().budget_for("claude") == 5.0 and settings().budget_for("grok") == 3.0
