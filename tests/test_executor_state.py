"""The executor must remember balances between runs and run each batch once."""
import json
from datetime import datetime, timezone

from apps.executor.main import run_once
from libs.store import load_state, read_jsonl

from .helpers import buy, sell, write_batch, write_prices

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
T0_LATER = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)
T1 = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)


def cash(data_dir, agent="claude"):
    return load_state(data_dir)["agents"][agent]["cash"]


def test_state_persists_between_runs(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    write_batch(tmp_path, "b1", [buy(pct=20)])
    run_once(tmp_path, now=T0)
    assert cash(tmp_path) == 20.0
    write_batch(tmp_path, "b2", [buy(pct=20)])
    run_once(tmp_path, now=T0_LATER)
    # Second buy is 20% of the CURRENT ~25 capital, from the remaining 20 cash.
    assert 14.9 < cash(tmp_path) < 15.1


def test_same_batch_never_runs_twice(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    write_batch(tmp_path, "b1", [buy(pct=20)])
    first = run_once(tmp_path, now=T0)
    second = run_once(tmp_path, now=T0_LATER)
    assert len(first["executed"]) == 1
    assert second["skipped_batch"] and second["executed"] == []
    assert cash(tmp_path) == 20.0
    assert len(list(read_jsonl(tmp_path / "trades.jsonl"))) == 1


def test_legacy_list_batch_runs_once(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    (tmp_path / "decisions.json").write_text(json.dumps([buy(pct=10)]))
    run_once(tmp_path, now=T0)
    run_once(tmp_path, now=T0_LATER)
    assert cash(tmp_path) == 22.5


def test_trade_history_is_kept(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    for i in range(3):
        write_batch(tmp_path, f"b{i}", [buy(pct=5)])
        run_once(tmp_path, now=T0)
    assert len(list(read_jsonl(tmp_path / "trades.jsonl"))) == 3


def test_trade_count_resets_on_new_day(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    for i in range(4):
        write_batch(tmp_path, f"d0-{i}", [buy(pct=5)])
        run_once(tmp_path, now=T0)
    assert load_state(tmp_path)["agents"]["claude"]["trades_today"] == 3  # 4th rejected
    assert any("trades today" in r["reason"] for r in read_jsonl(tmp_path / "rejected.jsonl"))
    write_batch(tmp_path, "d1", [buy(pct=5)])
    run_once(tmp_path, now=T1)
    assert load_state(tmp_path)["agents"]["claude"]["trades_today"] == 1


def test_stop_loss_sells_even_after_daily_trade_limit(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    for i in range(3):
        write_batch(tmp_path, f"b{i}", [buy(pct=5)])
        run_once(tmp_path, now=T0)
    write_prices(tmp_path, {"BTC/USDT": 89_000.0})  # -11%: below the -10% stop
    result = run_once(tmp_path, now=T0_LATER)
    assert [t["side"] for t in result["executed"]] == ["sell"]
    assert "stop-loss" in result["executed"][0]["reason"]
    assert load_state(tmp_path)["agents"]["claude"]["holdings"] == {}


def test_small_dip_does_not_trigger_stop_loss(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    write_batch(tmp_path, "b1", [buy(pct=20)])
    run_once(tmp_path, now=T0)
    write_prices(tmp_path, {"BTC/USDT": 95_000.0})
    assert run_once(tmp_path, now=T0_LATER)["executed"] == []


def test_daily_stop_blocks_new_buys(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0, "ETH/USDT": 3_000.0})
    write_batch(tmp_path, "b1", [buy(pct=25, symbol="BTC/USDT"), buy(pct=25, symbol="ETH/USDT")])
    run_once(tmp_path, now=T1)
    # Simulate a -37% day: the day started at 40, the agent is now worth ~25.
    state = json.loads((tmp_path / "state.json").read_text())
    state["agents"]["claude"]["day_start_capital"] = 40.0
    (tmp_path / "state.json").write_text(json.dumps(state))
    write_batch(tmp_path, "b2", [buy(pct=5, symbol="BTC/USDT")])
    result = run_once(tmp_path, now=T1)
    assert result["executed"] == []
    assert "daily stop" in result["rejected"][0]["reason"]


def test_full_sell_closes_position(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    write_batch(tmp_path, "b1", [buy(pct=20)])
    run_once(tmp_path, now=T0)
    write_batch(tmp_path, "b2", [sell(pct=100)])
    run_once(tmp_path, now=T0_LATER)
    agent = load_state(tmp_path)["agents"]["claude"]
    assert agent["holdings"] == {}
    assert 24.9 < agent["cash"] < 25.0  # lost two 0.1% fees


def test_kill_switch_changes_nothing(tmp_path, monkeypatch):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    write_batch(tmp_path, "b1", [buy(pct=20)])
    monkeypatch.setenv("KILL_SWITCH", "true")
    run_once(tmp_path, now=T0)
    assert not (tmp_path / "trades.jsonl").exists()


def test_every_agent_starts_with_its_budget(tmp_path):
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    run_once(tmp_path, now=T0)
    agents = load_state(tmp_path)["agents"]
    assert set(agents) == {"claude", "chatgpt", "grok", "baseline"}
    assert all(a["cash"] == 25.0 for a in agents.values())


def test_batch_waits_until_prices_exist(tmp_path):
    write_batch(tmp_path, "b1", [buy(pct=20)])
    first = run_once(tmp_path, now=T0)  # no prices.json yet
    assert first["skipped_batch"] and first["rejected"] == []
    write_prices(tmp_path, {"BTC/USDT": 100_000.0})
    second = run_once(tmp_path, now=T0_LATER)
    assert len(second["executed"]) == 1
