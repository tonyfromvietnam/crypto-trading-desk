"""ChatGPT agent (OpenAI API) — stub, same interface as ClaudeAgent.

To enable: set OPENAI_API_KEY and implement decide_batch(), mirroring
libs/llm/claude.py: same batch_prompt, same DECISION_SCHEMA, record
usage with make_usage() and add the model's price to costs.py.
Until then it returns hold, so the comparison cannot silently
favour one agent by trading without a key.
"""
from __future__ import annotations

import os

from .base import BatchResult, MarketView, Portfolio, hold_all


class OpenAIAgent:
    name = "chatgpt"

    def __init__(self, model: str = "gpt-5") -> None:
        self.model = model
        self.api_key = os.environ.get("OPENAI_API_KEY", "")

    def decide_batch(self, markets: list[MarketView], portfolio: Portfolio,
                     extra_context: str = "") -> BatchResult:
        if not self.api_key:
            return BatchResult(hold_all(markets, "no API key — stub, not enabled"))
        # TODO: implement, then remove this line.
        return BatchResult(hold_all(markets, "OpenAIAgent is a stub — implement decide_batch() first"))
