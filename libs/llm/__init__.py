"""LLM agents: Muse (primary), with stubs for OpenAI (ChatGPT) and xAI (Grok)."""
from .base import parse_decision
from .claude import ClaudeAgent, ClaudeAgentError
from .openai_stub import OpenAIAgent
from .grok_stub import GrokAgent

__all__ = [
    "parse_decision",
    "ClaudeAgent",
    "ClaudeAgentError",
    "OpenAIAgent",
    "GrokAgent",
]
