"""File-based storage for the desk (Postgres can replace this later).

data/state.json        agents' balances, processed decision batches, benchmark
data/trades.jsonl      every executed trade, append-only (full history)
data/rejected.jsonl    every rejected decision, append-only
data/llm_costs.jsonl   every LLM call and what it cost, append-only
data/price_history.jsonl  every ingest snapshot, append-only

Writes are atomic (write to a temp file, then rename), so a crash
mid-write never leaves a half-written state.json.
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any, Iterator

from libs.risk import AgentState

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
MAX_PROCESSED_BATCHES = 500


def read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, default=str))
    os.replace(tmp, path)


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(record, default=str) + "\n")


def read_jsonl(path: Path) -> Iterator[dict]:
    if not path.exists():
        return
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue  # a torn last line after a crash — skip it


def agent_to_dict(s: AgentState) -> dict:
    return {
        "starting_capital": s.starting_capital, "capital": s.capital, "cash": s.cash,
        "holdings": s.holdings, "entry_prices": s.entry_prices,
        "trades_today": s.trades_today, "trade_date": s.trade_date.isoformat(),
        "daily_pnl_pct": s.daily_pnl_pct, "day_start_capital": s.day_start_capital,
        "peak_capital": s.peak_capital, "last_buy_at": s.last_buy_at,
    }


def agent_from_dict(name: str, d: dict, default_capital: float) -> AgentState:
    start = float(d.get("starting_capital", default_capital))
    capital = float(d.get("capital", start))
    trade_date = d.get("trade_date")
    return AgentState(
        agent=name,
        starting_capital=start,
        capital=capital,
        cash=float(d.get("cash", start)),
        holdings={k: float(v) for k, v in d.get("holdings", {}).items()},
        entry_prices={k: float(v) for k, v in d.get("entry_prices", {}).items()},
        trades_today=int(d.get("trades_today", 0)),
        trade_date=date.fromisoformat(trade_date) if trade_date else date.today(),
        daily_pnl_pct=float(d.get("daily_pnl_pct", 0.0)),
        day_start_capital=float(d.get("day_start_capital", capital)),
        peak_capital=float(d.get("peak_capital", max(start, capital))),
        last_buy_at=d.get("last_buy_at"),
    )


def load_state(data_dir: Path = DATA_DIR) -> dict:
    """Return {"agents": {...}, "processed_batches": [...], "benchmark": {...}}."""
    raw = read_json(data_dir / "state.json", {})
    agents = raw.get("agents", {}) if isinstance(raw, dict) else {}
    # Drop junk from the old, buggy format (nested "agents"/"trades" keys).
    agents = {k: v for k, v in agents.items()
              if isinstance(v, dict) and k not in ("agents", "trades", "rejected")}
    return {
        "agents": agents,
        "processed_batches": list(raw.get("processed_batches", [])),
        "benchmark": raw.get("benchmark", {}),
        "mode": raw.get("mode", "paper"),
        "updated_at": raw.get("updated_at"),
    }


def save_state(state: dict, data_dir: Path = DATA_DIR) -> None:
    state["processed_batches"] = state.get("processed_batches", [])[-MAX_PROCESSED_BATCHES:]
    write_json(data_dir / "state.json", state)
