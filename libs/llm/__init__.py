"""Agents: Claude (implemented), ChatGPT and Grok (stubs), Baseline (DCA, no LLM).

Every agent has the same interface:
    decide_batch(markets, portfolio, extra_context="") -> BatchResult
"""
from .base import BatchResult, MarketView, Portfolio, parse_decision, parse_decisions
from .baseline import BaselineAgent
from .claude import ClaudeAgent, ClaudeAgentError
from .grok_stub import GrokAgent
from .openai_stub import OpenAIAgent


def make_agents() -> dict:
    return {
        "claude": ClaudeAgent(),
        "chatgpt": OpenAIAgent(),
        "grok": GrokAgent(),
        "baseline": BaselineAgent(),
    }


__all__ = [
    "BatchResult",
    "MarketView",
    "Portfolio",
    "parse_decision",
    "parse_decisions",
    "BaselineAgent",
    "ClaudeAgent",
    "ClaudeAgentError",
    "GrokAgent",
    "OpenAIAgent",
    "make_agents",
]
