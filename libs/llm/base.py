"""Shared helpers: parse a structured JSON decision from LLM text.

The LLM must return JSON like:
  {"action": "buy", "symbol": "BTC/USDT", "amount_pct": 10,
   "reason": "RSI oversold, support held", "confidence": 0.7}

Anything else is rejected and treated as hold. Never parse free text
into a trade.
"""
from __future__ import annotations

import json
import re

from libs.risk import Decision

_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def parse_decision(text: str) -> Decision:
    """Parse LLM output into a Decision. Raises ValueError on bad input."""
    if not text or not text.strip():
        raise ValueError("empty LLM response")
    match = _JSON_RE.search(text)
    if not match:
        raise ValueError("no JSON object found in LLM response")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in LLM response: {exc}") from exc
    try:
        decision = Decision(
            action=str(data["action"]),
            symbol=str(data["symbol"]),
            amount_pct=float(data["amount_pct"]),
            reason=str(data.get("reason", "")),
            confidence=float(data.get("confidence", 0.0)),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"missing or invalid decision field: {exc}") from exc
    return decision.normalised()


def decision_prompt(symbol: str, price: float, change_24h_pct: float, cash: float) -> str:
    """Prompt used by every agent, so the comparison is fair."""
    return (
        "You are a cautious spot crypto trader. Spot only, no leverage.\n"
        f"Symbol: {symbol}, price: {price}, 24h change: {change_24h_pct:.1f}%.\n"
        f"Cash available: £{cash:.2f}.\n"
        "Reply with ONLY a JSON object, no other text:\n"
        '{"action": "buy"|"sell"|"hold", "symbol": "BTC/USDT", '
        '"amount_pct": 10, "reason": "short reason", "confidence": 0.7}\n'
        "amount_pct is % of capital, max 25. confidence is 0-1. "
        "If unsure, choose hold with confidence below 0.5."
    )
