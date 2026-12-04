"""Live exchange wrapper (CCXT). NOT used by default.

Live trading is only enabled when ALL of these are true:
  1. PAPER_TRADING=false in the environment
  2. A real exchange API key is present (EXCHANGE_API_KEY)
  3. The key was created with trade-only permission — NEVER withdrawal.

If any of these is false, this module refuses to trade and the
caller must fall back to PaperExchange. Paper trading is the default.
"""
from __future__ import annotations

import os


def live_trading_enabled() -> bool:
    if os.environ.get("PAPER_TRADING", "true").lower() != "false":
        return False
    return bool(os.environ.get("EXCHANGE_API_KEY"))


class LiveExchange:
    """Thin CCXT wrapper. Raises unless live trading is explicitly enabled."""

    def __init__(self, exchange_id: str = "binance") -> None:
        if not live_trading_enabled():
            raise RuntimeError(
                "Live trading is disabled. Set PAPER_TRADING=false and "
                "provide EXCHANGE_API_KEY to enable it — and make sure the "
                "key is trade-only, never withdrawal."
            )
        import ccxt  # imported lazily so paper mode needs no ccxt

        cls = getattr(ccxt, exchange_id)
        self.client = cls(
            {
                "apiKey": os.environ["EXCHANGE_API_KEY"],
                "secret": os.environ["EXCHANGE_API_SECRET"],
                "enableRateLimit": True,
            }
        )
        self.exchange_id = exchange_id

    def fetch_price(self, symbol: str) -> float:
        ticker = self.client.fetch_ticker(symbol)
        return float(ticker["last"])

    def create_order(self, symbol: str, side: str, amount: float) -> dict:
        # Spot market order only. No leverage, no futures, no margin.
        return self.client.create_market_order(symbol, side, amount)
