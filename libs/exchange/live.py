"""Exchange wrapper (CCXT) for sandbox and live trading. NOT used by default.

Modes (see libs/config.py trading_mode):
  sandbox  TRADING_MODE=sandbox + an exchange key made on Binance's
           testnet / demo site. Real API, fake money. EXCHANGE_SANDBOX
           picks the environment: "demo" (Binance Demo Trading) or
           "test" (testnet.binance.vision). Keys from one do not work
           on the other, or on the real exchange.
  live     TRADING_MODE=live AND PAPER_TRADING=false AND a real key.
           The key must be trade-only — NEVER withdrawal.

Each agent still has its own virtual budget (£25 by default): the
exchange account is shared, the bookkeeping is per agent. Fees are
estimated with FEE_RATE, booked the same way as in paper mode, so the
comparison between modes stays fair.
"""
from __future__ import annotations

import os

from libs.config import trading_mode
from libs.risk import AgentState, Trade, fee_for_trade

from .paper import apply_buy, apply_sell


def live_trading_enabled() -> bool:
    """True only for REAL-money trading with a key present."""
    return trading_mode() == "live" and bool(os.environ.get("EXCHANGE_API_KEY"))


def sandbox_enabled() -> bool:
    return trading_mode() == "sandbox" and bool(os.environ.get("EXCHANGE_API_KEY"))


class LiveExchange:
    """Thin CCXT wrapper. Raises unless sandbox or live trading is explicitly enabled."""

    def __init__(self, exchange_id: str | None = None, fee_rate: float = 0.001) -> None:
        if not (live_trading_enabled() or sandbox_enabled()):
            raise RuntimeError(
                "Exchange trading is disabled. Use TRADING_MODE=sandbox with a "
                "testnet/demo key, or TRADING_MODE=live + PAPER_TRADING=false with "
                "a real key — and make sure the key is trade-only, never withdrawal."
            )
        import ccxt  # imported lazily so paper mode needs no ccxt

        exchange_id = exchange_id or os.environ.get("EXCHANGE_ID", "binance")
        cls = getattr(ccxt, exchange_id)
        self.client = cls(
            {
                "apiKey": os.environ["EXCHANGE_API_KEY"],
                "secret": os.environ.get("EXCHANGE_API_SECRET", ""),
                "enableRateLimit": True,
                "options": {"defaultType": "spot"},  # spot only: no futures, no margin
            }
        )
        self.mode = trading_mode()
        if self.mode == "sandbox":
            env = os.environ.get("EXCHANGE_SANDBOX", "demo").strip().lower()
            # Must be called before any other request.
            if env == "demo":
                self.client.enable_demo_trading(True)  # demo.binance.com keys
            else:
                self.client.set_sandbox_mode(True)  # testnet.binance.vision keys
        self.exchange_id = exchange_id
        self.fee_rate = fee_rate
        self.trades: list[Trade] = []

    def fetch_price(self, symbol: str) -> float:
        return float(self.client.fetch_ticker(symbol)["last"])

    def _market_order(self, symbol: str, side: str, units: float, ref_price: float) -> tuple[float, float]:
        """Place a spot market order. Returns (filled units, average price)."""
        amount = float(self.client.amount_to_precision(symbol, units))
        if amount <= 0:
            raise ValueError(f"order too small after rounding: {units} {symbol}")
        order = self.client.create_market_order(symbol, side, amount)
        filled = float(order.get("filled") or amount)
        average = float(order.get("average") or ref_price)
        return filled, average

    def buy(self, state: AgentState, symbol: str, price: float, amount_pct: float) -> Trade | None:
        notional = min(state.capital * amount_pct / 100.0, state.cash)
        if notional <= 0 or price <= 0:
            return None
        filled, average = self._market_order(symbol, "buy", notional / price, price)
        cost = filled * average
        fee = fee_for_trade(cost, self.fee_rate)
        units = (cost - fee) / average
        apply_buy(state, symbol, units, average, cost, fee)
        trade = Trade(state.agent, symbol, "buy", units, average, cost, fee)
        self.trades.append(trade)
        return trade

    def sell(self, state: AgentState, symbol: str, price: float, amount_pct: float) -> Trade | None:
        held = state.holdings.get(symbol, 0.0)
        if held <= 0 or price <= 0:
            return None
        filled, average = self._market_order(symbol, "sell", held * min(amount_pct, 100.0) / 100.0, price)
        filled = min(filled, held)
        notional = filled * average
        fee = fee_for_trade(notional, self.fee_rate)
        apply_sell(state, symbol, filled, notional, fee)
        trade = Trade(state.agent, symbol, "sell", filled, average, notional, fee)
        self.trades.append(trade)
        return trade


def make_exchange():
    """The exchange for the current TRADING_MODE. Paper unless explicitly enabled."""
    from .paper import PaperExchange

    if trading_mode() == "paper":
        return PaperExchange()
    return LiveExchange()  # raises loudly if the key is missing — never silently trades paper
