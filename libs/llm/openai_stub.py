"""ChatGPT agent (OpenAI API) — stub, same interface as ClaudeAgent.

To enable: set OPENAI_API_KEY and implement the call in decide(),
mirroring libs/llm/claude.py, then return parse_decision(text).
Until then it returns hold, so the comparison cannot silently
favour one agent by trading without a key.
"""
from __future__ import annotations

import os

from libs.risk import Decision


class OpenAIAgent:
    name = "chatgpt"

    def __init__(self, model: str = "gpt-5") -> None:
        self.model = model
        self.api_key = os.environ.get("OPENAI_API_KEY", "")

    def decide(self, symbol: str, price: float, change_24h_pct: float, cash: float) -> Decision:
        if not self.api_key:
            return Decision("hold", symbol, 0, "no API key — stub, not enabled", 0.0)
        # TODO: implement with the openai package, same prompt as claude.py.
        raise NotImplementedError("OpenAIAgent is a stub — implement decide() first")
