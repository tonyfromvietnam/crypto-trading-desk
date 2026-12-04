"""Runtime settings, read from the environment each time they are needed.

Accounting currency: every balance, fee and P&L is kept in USDT (the
quote currency of the pairs we trade). LLM API costs are billed in USD,
and 1 USDT ~= 1 USD, so "net P&L after API costs" is a plain subtraction.
The £25-per-agent budget is converted once with USD_PER_GBP.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

AGENTS = ["claude", "chatgpt", "grok", "baseline"]
LLM_AGENTS = ["claude", "chatgpt", "grok"]


def _f(name: str, default: str) -> float:
    return float(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    # Money
    agent_capital_gbp: float
    usd_per_gbp: float  # approximate; update it now and then
    # LLM cost control
    monthly_llm_budget_usd: float  # per LLM agent; above it the agent holds
    screen_model: str  # cheap first pass
    confirm_model: str  # stronger second opinion, only when the screen wants to trade
    # When to call an LLM at all (checks are free, calls are not)
    signal_move_pct: float  # call when any price moved this much since the last call
    min_call_gap_minutes: float  # never call more often than this
    max_silence_hours: float  # call at least this often, even in a quiet market
    # Baseline (DCA) agent
    dca_symbol: str
    dca_pct: float  # % of starting capital per buy
    dca_interval_days: float

    @property
    def agent_capital_usdt(self) -> float:
        return round(self.agent_capital_gbp * self.usd_per_gbp, 2)

    def to_gbp(self, usdt: float) -> float:
        return usdt / self.usd_per_gbp

    def budget_for(self, agent: str) -> float:
        """Monthly decision budget (USD): <AGENT>_MONTHLY_BUDGET_USD, else the default."""
        override = os.environ.get(f"{agent.upper()}_MONTHLY_BUDGET_USD", "").strip()
        if override:
            return float(override)
        return self.monthly_llm_budget_usd


def settings() -> Settings:
    return Settings(
        agent_capital_gbp=_f("AGENT_CAPITAL_GBP", "25"),
        usd_per_gbp=_f("USD_PER_GBP", "1.27"),
        monthly_llm_budget_usd=_f("MONTHLY_LLM_BUDGET_USD", "3"),
        screen_model=os.environ.get("SCREEN_MODEL", "claude-haiku-5-5"),
        confirm_model=os.environ.get("CONFIRM_MODEL", "claude-sonnet-5-5"),
        signal_move_pct=_f("SIGNAL_MOVE_PCT", "3"),
        min_call_gap_minutes=_f("MIN_CALL_GAP_MINUTES", "60"),
        max_silence_hours=_f("MAX_SILENCE_HOURS", "24"),
        dca_symbol=os.environ.get("DCA_SYMBOL", "BTC/USDT"),
        dca_pct=_f("DCA_PCT", "25"),
        dca_interval_days=_f("DCA_INTERVAL_DAYS", "7"),
    )


def trading_mode() -> str:
    """paper (default) | sandbox (Binance testnet/demo, fake money) | live (real money).

    Real money needs TWO switches: TRADING_MODE=live AND PAPER_TRADING=false,
    plus an exchange key. Anything unclear falls back to paper.
    """
    mode = os.environ.get("TRADING_MODE", "paper").strip().lower()
    if mode == "live":
        if os.environ.get("PAPER_TRADING", "true").lower() != "false":
            return "paper"
        return "live"
    if mode == "sandbox":
        return "sandbox"
    return "paper"
