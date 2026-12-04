"""Web news via Exa (https://exa.ai), used by the Claude agent.

One search per decision round, for all coins together: the newest
articles from the last NEWS_LOOKBACK_HOURS (default 24), NEWS_RESULTS
(default 5) results with short highlights. Exa reports the exact cost
of each search (`costDollars.total`); it is logged under the agent that
used the news, so it counts in that agent's budget and P&L.

No EXA_API_KEY -> no news, no cost. Any error -> no news (the agent
still decides on price data alone; the error is noted in its sources).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from libs.llm.costs import UsageRecord, make_usage

API_URL = "https://api.exa.ai/search"
# Fallback if a response has no cost field: the top of Exa's published band.
FALLBACK_COST_USD = 0.015

COIN_NAMES = {"BTC": "Bitcoin", "ETH": "Ethereum", "SOL": "Solana"}


@dataclass
class NewsResult:
    context: str = ""  # text for the prompt's "outside information" slot
    sources: list[str] = field(default_factory=list)
    usage: list[UsageRecord] = field(default_factory=list)
    error: str = ""


def news_enabled() -> bool:
    return bool(os.environ.get("EXA_API_KEY"))


def build_query(symbols: list[str]) -> str:
    names = [COIN_NAMES.get(s.split("/")[0], s.split("/")[0]) for s in symbols]
    return f"Latest market-moving news about {', '.join(names)} (crypto)"


def fetch_news(symbols: list[str], agent: str, session=None, now: datetime | None = None) -> NewsResult:
    result = NewsResult()
    key = os.environ.get("EXA_API_KEY", "")
    if not key and session is None:
        return result
    now = now or datetime.now(timezone.utc)
    hours = float(os.environ.get("NEWS_LOOKBACK_HOURS", "24"))
    body = {
        "query": build_query(symbols),
        "category": "news",
        "numResults": int(os.environ.get("NEWS_RESULTS", "5")),
        "startPublishedDate": (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "contents": {"highlights": {"verbosity": "standard"}},
    }
    try:
        if session is None:
            import requests

            session = requests
        resp = session.post(API_URL, json=body, timeout=30,
                            headers={"x-api-key": key, "Content-Type": "application/json"})
        if resp.status_code != 200:
            raise RuntimeError(f"Exa HTTP {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        cost = (data.get("costDollars") or {}).get("total")
        rec = make_usage(agent, "exa-search", 0, 0, "news")
        rec.cost_usd = round(float(cost), 8) if cost is not None else FALLBACK_COST_USD
        result.usage.append(rec)
        lines = []
        for r in data.get("results", []):
            title, url = r.get("title") or "(no title)", r.get("url", "")
            snippet = " ".join(r.get("highlights") or [])[:400]
            lines.append(f"- [{r.get('publishedDate', '')[:10]}] {title} ({url}): {snippet}")
            result.sources.append(f"news:{url}")
        if lines:
            result.context = "Recent news (web search):\n" + "\n".join(lines)
    except Exception as exc:  # no news is better than no decision
        result.error = str(exc)
        result.sources.append(f"news-error: {exc}"[:200])
    return result
