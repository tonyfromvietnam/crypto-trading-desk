"""Claude agent (Anthropic API).

Cost control, in order:
  1. No ANTHROPIC_API_KEY        -> hold, no call.
  2. Monthly budget used up      -> hold, no call (MONTHLY_LLM_BUDGET_USD).
  3. Screen with a cheap model   (SCREEN_MODEL, default Claude Haiku 5.5).
     All holds -> stop here: one cheap call.
  4. Confirm with a stronger one (CONFIRM_MODEL, default Claude Sonnet 5.5),
     only when the screen wants to trade. Its answer is the decision.
     Set CONFIRM_MODEL="" to trade on the screen's answer alone.

Both calls get the same prompt and must answer in a fixed JSON schema
(structured outputs). Any error or refusal -> hold, never trade blind.

News: with EXA_API_KEY set, Claude first fetches recent web news (one
Exa search for all coins). Both the screen and the confirm call see it,
the article links are logged as sources, and the search cost counts in
Claude's budget (set CLAUDE_MONTHLY_BUDGET_USD=5 to leave room for it).
"""
from __future__ import annotations

import os

from libs.config import settings
from libs.risk import Decision
from libs.risk.rules import MIN_CONFIDENCE

from .base import DECISION_SCHEMA, BatchResult, MarketView, Portfolio, batch_prompt, hold_all, parse_decisions
from .costs import budget_exhausted, make_usage


class ClaudeAgentError(RuntimeError):
    pass


class ClaudeAgent:
    name = "claude"

    def __init__(self, screen_model: str | None = None, confirm_model: str | None = None,
                 client=None, news_session=None) -> None:
        cfg = settings()
        self.screen_model = screen_model if screen_model is not None else cfg.screen_model
        self.confirm_model = confirm_model if confirm_model is not None else cfg.confirm_model
        self.budget_usd = cfg.budget_for(self.name)
        self.api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        self._client = client  # injectable for tests
        self._news_session = news_session

    @property
    def client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(api_key=self.api_key)
        return self._client

    def _call(self, model: str, prompt: str, purpose: str, result: BatchResult) -> list[Decision]:
        params = dict(
            model=model,
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low",
                           "format": {"type": "json_schema", "schema": DECISION_SCHEMA}},
        )
        if model.startswith("claude-haiku"):
            # A short classification: no thinking needed (allowed at low effort).
            params["thinking"] = {"type": "disabled"}
            response = self.client.messages.create(**params)
        else:
            # Server-side fallback: if the model declines, the API re-runs the
            # request on a fallback model inside the same call.
            response = self.client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params)
        usage = response.usage
        result.usage.append(make_usage(self.name, getattr(response, "model", model) or model,
                                       usage.input_tokens, usage.output_tokens, purpose))
        if response.stop_reason == "refusal":
            raise ClaudeAgentError(f"{model} declined the request")
        if response.stop_reason == "max_tokens":
            raise ClaudeAgentError(f"{model} hit max_tokens before finishing")
        text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
        return parse_decisions(text)

    def decide_batch(self, markets: list[MarketView], portfolio: Portfolio,
                     extra_context: str = "") -> BatchResult:
        result = BatchResult(decisions=[])
        if not self.api_key and self._client is None:
            result.decisions = hold_all(markets, "no API key — paper demo mode")
            return result
        if budget_exhausted(self.name, self.budget_usd):
            result.decisions = hold_all(markets, f"monthly LLM budget ${self.budget_usd:.2f} reached")
            return result
        from libs.news.exa import fetch_news  # local import: libs.news imports libs.llm

        news = fetch_news([m.symbol for m in markets], self.name, session=self._news_session)
        result.usage += news.usage
        result.sources += news.sources
        context = "\n\n".join(c for c in (extra_context.strip(), news.context) if c)
        prompt = batch_prompt(markets, portfolio, context)
        try:
            screen = self._call(self.screen_model, prompt, "screen", result)
            wants_trade = any(d.action != "hold" and d.confidence >= MIN_CONFIDENCE for d in screen)
            if not wants_trade or not self.confirm_model:
                result.decisions = screen
                return result
            result.decisions = self._call(self.confirm_model, prompt, "confirm", result)
        except Exception as exc:  # API error, bad JSON, refusal -> hold
            result.decisions = hold_all(markets, f"agent error: {exc}")
        return result
