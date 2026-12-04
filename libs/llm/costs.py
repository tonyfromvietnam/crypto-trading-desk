"""LLM cost ledger: every call is recorded, every agent has a monthly budget.

Costs are counted in USD (~= USDT) and subtracted from the agent's
trading P&L on the dashboard, so an agent that trades well but costs
more in API calls than it earns shows up as a loss.

Prices are per 1M tokens (input, output), Anthropic first-party list
prices as of late 2026. Check https://platform.claude.com/docs/en/about-claude/pricing
and update this table when they change. Haiku 5.5's price is for
prompts up to 100K tokens — ours are a few hundred.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import libs.store as store
from libs.store import append_jsonl, read_jsonl

PRICES_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
    # xAI (Grok) reports the exact cost of each call, X search included,
    # so Grok does not need an entry here. Add OpenAI models when implemented.
}
# Unknown model: assume an expensive one, so the budget errs on the safe side.
UNKNOWN_PRICE = (10.00, 50.00)


@dataclass
class UsageRecord:
    agent: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    purpose: str = ""  # screen | confirm | ...
    ts: str = ""


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = PRICES_PER_MTOK.get(model, UNKNOWN_PRICE)
    return round(input_tokens * pin / 1e6 + output_tokens * pout / 1e6, 8)


def make_usage(agent: str, model: str, input_tokens: int, output_tokens: int, purpose: str = "") -> UsageRecord:
    return UsageRecord(agent, model, int(input_tokens), int(output_tokens),
                       cost_usd(model, input_tokens, output_tokens), purpose,
                       datetime.now(timezone.utc).isoformat())


def _dir(data_dir: Path | None) -> Path:
    return data_dir if data_dir is not None else store.DATA_DIR


def record_usage(records: list[UsageRecord], data_dir: Path | None = None) -> None:
    for r in records:
        append_jsonl(_dir(data_dir) / "llm_costs.jsonl", asdict(r))


def spend_usd(agent: str | None = None, month: str | None = None, data_dir: Path | None = None,
              *, purpose: str | None = None, exclude_purpose: str | None = None) -> float:
    """Total spend, optionally for one agent, one month ("YYYY-MM"), and/or
    calls whose purpose starts (or does not start) with a prefix."""
    total = 0.0
    for r in read_jsonl(_dir(data_dir) / "llm_costs.jsonl"):
        if agent and r.get("agent") != agent:
            continue
        if month and not str(r.get("ts", "")).startswith(month):
            continue
        p = str(r.get("purpose", ""))
        if purpose and not p.startswith(purpose):
            continue
        if exclude_purpose and p.startswith(exclude_purpose):
            continue
        total += float(r.get("cost_usd", 0.0))
    return round(total, 6)


def current_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def budget_exhausted(agent: str, budget_usd: float, data_dir: Path | None = None) -> bool:
    """Decision budget. Grok's X-watching has its own budget (purpose "watch")."""
    return spend_usd(agent, current_month(), data_dir, exclude_purpose="watch") >= budget_usd


def watch_budget_exhausted(agent: str, budget_usd: float, data_dir: Path | None = None) -> bool:
    return spend_usd(agent, current_month(), data_dir, purpose="watch") >= budget_usd
