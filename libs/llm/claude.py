"""Muse agent (Anthropic API) — the primary agent.

If ANTHROPIC_API_KEY is missing, the agent falls back to a
deterministic, conservative rule (hold) so the system still runs
in paper mode without keys. It never invents a trade.
"""
from __future__ import annotations

import os

from libs.risk import Decision
from .base import decision_prompt, parse_decision


class ClaudeAgentError(RuntimeError):
    pass


class ClaudeAgent:
    name = "claude"

    def __init__(self, model: str = "claude-sonnet-4-5") -> None:
        self.model = model
        self.api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    def decide(self, symbol: str, price: float, change_24h_pct: float, cash: float) -> Decision:
        prompt = decision_prompt(symbol, price, change_24h_pct, cash)
        if not self.api_key:
            # No key: stay in paper/demo mode, do nothing.
            return Decision("hold", symbol, 0, "no API key — paper demo mode", 0.0)
        try:
            import anthropic

            client = anthropic.Anthropic(api_key=self.api_key)
            msg = client.messages.create(
                model=self.model,
                max_tokens=300,
                messages=[{"role": "user", "content": prompt}],
            )
            text = "".join(block.text for block in msg.content if hasattr(block, "text"))
            return parse_decision(text)
        except Exception as exc:  # API error, bad JSON, etc. -> hold, never trade blind
            raise ClaudeAgentError(f"Muse decision failed: {exc}") from exc
