"""Baseline agent: dollar-cost averaging (DCA) into one coin. No LLM, no API cost.

Every DCA_INTERVAL_DAYS it buys DCA_PCT% of its starting capital of
DCA_SYMBOL (default: 25% of BTC/USDT every 7 days, fully invested after
4 buys), and never sells. It goes through the same risk filter and pays
the same fees as every other agent.

This is the bar the AI agents must clear: "after fees and API costs,
does the bot beat simply buying and holding?"
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from libs.config import settings
from libs.risk import Decision

from .base import BatchResult, MarketView, Portfolio


class BaselineAgent:
    name = "baseline"

    def __init__(self, now: datetime | None = None) -> None:
        self._now = now

    def decide_batch(self, markets: list[MarketView], portfolio: Portfolio,
                     extra_context: str = "") -> BatchResult:
        cfg = settings()
        now = self._now or datetime.now(timezone.utc)
        decisions = []
        for m in markets:
            if m.symbol != cfg.dca_symbol:
                decisions.append(Decision("hold", m.symbol, 0, "DCA only buys " + cfg.dca_symbol, 1.0))
                continue
            due = True
            if portfolio.last_buy_at:
                last = datetime.fromisoformat(portfolio.last_buy_at)
                due = now - last >= timedelta(days=cfg.dca_interval_days)
            # amount_pct is % of current portfolio value; aim at DCA_PCT% of starting capital.
            pct = min(25.0, cfg.dca_pct * cfg.agent_capital_usdt / max(portfolio.capital, 1e-9))
            if due and portfolio.cash > 0.01 * portfolio.capital:
                decisions.append(Decision("buy", m.symbol, round(pct, 4), "scheduled DCA buy", 1.0))
            else:
                decisions.append(Decision("hold", m.symbol, 0, "DCA: not due / fully invested", 1.0))
        return BatchResult(decisions)
