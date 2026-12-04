"""LLMs are only called when something moved; the baseline always runs."""
import json
from datetime import datetime, timedelta, timezone

from apps.brain.main import run_once, should_call_llm
from libs.llm import BaselineAgent, BatchResult
from libs.llm.base import hold_all

from .helpers import write_prices

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def last(minutes_ago, prices):
    return {"last_llm_call_at": (NOW - timedelta(minutes=minutes_ago)).isoformat(), "last_llm_prices": prices}


def test_first_run_calls():
    assert should_call_llm(NOW, {"BTC/USDT": 100.0}, {})[0]


def test_no_move_no_call():
    assert not should_call_llm(NOW, {"BTC/USDT": 101.0}, last(120, {"BTC/USDT": 100.0}))[0]


def test_big_move_calls():
    assert should_call_llm(NOW, {"BTC/USDT": 96.0}, last(120, {"BTC/USDT": 100.0}))[0]


def test_big_move_too_soon_does_not_call():
    assert not should_call_llm(NOW, {"BTC/USDT": 90.0}, last(10, {"BTC/USDT": 100.0}))[0]


def test_long_silence_calls():
    assert should_call_llm(NOW, {"BTC/USDT": 100.0}, last(25 * 60, {"BTC/USDT": 100.0}))[0]


class CountingAgent:
    def __init__(self):
        self.calls = 0

    def decide_batch(self, markets, portfolio, extra_context=""):
        self.calls += 1
        return BatchResult(hold_all(markets, "test"))


def test_quiet_market_skips_llm_but_runs_baseline(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    (tmp_path / "brain_state.json").write_text(json.dumps(last(120, {"BTC/USDT": 100_000.0})))
    llm = CountingAgent()
    batch = run_once(tmp_path, agents={"claude": llm, "baseline": BaselineAgent(now=NOW)}, now=NOW)
    assert llm.calls == 0
    assert {d["agent"] for d in batch["decisions"]} == {"baseline"}
    assert batch["batch_id"]


def test_new_batch_id_every_run(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    agents = {"baseline": BaselineAgent(now=NOW)}
    assert run_once(tmp_path, agents=agents, now=NOW)["batch_id"] != run_once(tmp_path, agents=agents, now=NOW)["batch_id"]
