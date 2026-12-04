"""Hard risk rules for the trading desk.

These rules are enforced in code, in the executor, before any trade.
They are NOT just prompt instructions to the LLM.
"""
from .rules import (
    AgentState,
    Decision,
    MarketInfo,
    Trade,
    check_decision,
    fee_for_trade,
    kill_switch_active,
    mark_to_market,
    roll_day,
    stop_loss_hits,
)

__all__ = [
    "AgentState",
    "Decision",
    "MarketInfo",
    "Trade",
    "check_decision",
    "fee_for_trade",
    "kill_switch_active",
    "mark_to_market",
    "roll_day",
    "stop_loss_hits",
]
