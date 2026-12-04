"""Hard risk rules — enforced in code, never in a prompt alone.

Paper trading is the default. Real trading is disabled unless
PAPER_TRADING is explicitly set to "false" AND a real exchange
API key is present. Even then, withdrawal permission must never
be granted on the exchange API key (see docs/risk-rules.md).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

# --- Constants: change these only after a deliberate, reviewed decision ---
MAX_TRADE_PCT = 25.0          # max % of agent capital per trade
MAX_TRADES_PER_DAY = 3        # max trades per agent per day
STOP_LOSS_PCT = -10.0         # per-position stop-loss (checked by executor)
DAILY_STOP_PCT = -20.0        # daily loss that halts the agent for the day
MIN_LIQUIDITY_USD = 50_000.0
MIN_HOLDERS = 500
MIN_LISTED_AGE_HOURS = 1.0
FEE_RATE = 0.001              # 0.1% spot fee (Binance/Coinbase-style estimate)
MIN_CONFIDENCE = 0.5          # LLM decisions below this are treated as hold
ALLOWED_SYMBOLS = {"BTC/USDT", "ETH/USDT", "SOL/USDT"}
# Meme coins are only allowed from week 3, with a separate small budget.
# They are checked against liquidity / holders / age below, and must be
# listed in MEME_SYMBOLS in the executor config — never traded by default.
MEME_SYMBOLS: set[str] = set()

KILL_SWITCH_FILE = os.environ.get("KILL_SWITCH_FILE", "data/STOP")


def kill_switch_active() -> bool:
    """Kill switch: if the STOP file exists, or KILL_SWITCH=true, halt all trading."""
    if os.environ.get("KILL_SWITCH", "").lower() == "true":
        return True
    return os.path.exists(KILL_SWITCH_FILE)


@dataclass
class Decision:
    """A structured decision returned by an LLM agent."""

    action: str  # buy | sell | hold
    symbol: str
    amount_pct: float  # buy: % of agent capital (max 25). sell: % of the holding (max 100)
    reason: str
    confidence: float  # 0.0-1.0

    def normalised(self) -> "Decision":
        # Deliberately do NOT clamp amount_pct here: an oversized trade
        # must be REJECTED by check_decision, never silently shrunk.
        return Decision(
            action=self.action.strip().lower(),
            symbol=self.symbol.strip().upper(),
            amount_pct=float(self.amount_pct),
            reason=self.reason.strip(),
            confidence=max(0.0, min(float(self.confidence), 1.0)),
        )


@dataclass
class MarketInfo:
    symbol: str
    price: float
    liquidity_usd: float = 1_000_000.0
    holders: int = 10_000
    listed_age_hours: float = 720.0
    change_24h_pct: float = 0.0


@dataclass
class AgentState:
    agent: str
    starting_capital: float = 25.0
    capital: float = 25.0  # cash + holdings value, in USDT (see libs/config.py)
    cash: float = 25.0
    holdings: dict[str, float] = field(default_factory=dict)  # symbol -> units
    entry_prices: dict[str, float] = field(default_factory=dict)  # symbol -> avg cost/unit incl. fee
    trades_today: int = 0
    trade_date: date = field(default_factory=date.today)
    daily_pnl_pct: float = 0.0
    day_start_capital: float = 25.0
    peak_capital: float = 25.0
    last_buy_at: Optional[str] = None  # ISO time of the last buy (used by the DCA baseline)

    @property
    def drawdown_pct(self) -> float:
        if self.peak_capital <= 0:
            return 0.0
        return (self.capital - self.peak_capital) / self.peak_capital * 100.0


@dataclass
class Trade:
    agent: str
    symbol: str
    side: str  # buy | sell
    units: float
    price: float
    notional: float
    fee: float


def roll_day(state: AgentState, today: date) -> None:
    """New calendar day: reset the trade count and the daily P&L reference."""
    if state.trade_date != today:
        state.trade_date = today
        state.trades_today = 0
        state.day_start_capital = state.capital
        state.daily_pnl_pct = 0.0


def mark_to_market(state: AgentState, prices: dict[str, float]) -> None:
    """Revalue holdings at current prices; update peak and daily P&L."""
    value = state.cash
    for symbol, units in state.holdings.items():
        value += units * prices.get(symbol, state.entry_prices.get(symbol, 0.0))
    state.capital = round(value, 6)
    state.peak_capital = max(state.peak_capital, state.capital)
    if state.day_start_capital > 0:
        state.daily_pnl_pct = (state.capital - state.day_start_capital) / state.day_start_capital * 100


def stop_loss_hits(state: AgentState, prices: dict[str, float]) -> list[str]:
    """Symbols whose price is STOP_LOSS_PCT or more below the average entry price."""
    hits = []
    for symbol, units in state.holdings.items():
        entry = state.entry_prices.get(symbol)
        price = prices.get(symbol)
        if units <= 0 or not entry or not price:
            continue
        if (price - entry) / entry * 100 <= STOP_LOSS_PCT:
            hits.append(symbol)
    return hits


def fee_for_trade(notional: float, fee_rate: float = FEE_RATE) -> float:
    """Spot fee on a trade. Fees are why small, frequent trades lose money."""
    return round(abs(notional) * fee_rate, 6)


def check_decision(
    decision: Decision,
    market: MarketInfo,
    state: AgentState,
    *,
    allow_meme: bool = False,
) -> tuple[bool, str]:
    """Return (allowed, reason). Reject loudly; never silently shrink a trade.

    Order matters: kill switch first, then account halts, then the trade itself.
    """
    d = decision.normalised()

    if kill_switch_active():
        return False, "kill switch active — all trading halted"
    if d.action not in ("buy", "sell", "hold"):
        return False, f"invalid action: {d.action!r}"
    if d.action == "hold":
        return True, "hold — no trade"
    if d.confidence < MIN_CONFIDENCE:
        return False, f"confidence {d.confidence:.2f} below minimum {MIN_CONFIDENCE}"
    if d.symbol not in ALLOWED_SYMBOLS and not (allow_meme and d.symbol in MEME_SYMBOLS):
        return False, f"symbol {d.symbol} not in allowed list"
    # Buy size is % of agent capital (capped at MAX_TRADE_PCT). Sell size is
    # % of the holding: closing a position must be possible in one trade.
    if d.action == "buy" and (d.amount_pct <= 0 or d.amount_pct > MAX_TRADE_PCT):
        return False, f"amount {d.amount_pct}% exceeds max {MAX_TRADE_PCT}% per trade"
    if d.action == "sell" and (d.amount_pct <= 0 or d.amount_pct > 100):
        return False, f"sell amount {d.amount_pct}% must be between 0 and 100% of the holding"
    if d.action == "sell" and state.holdings.get(d.symbol, 0.0) <= 0:
        return False, f"nothing to sell: no {d.symbol} held"
    if state.trades_today >= MAX_TRADES_PER_DAY:
        return False, f"already {state.trades_today} trades today (max {MAX_TRADES_PER_DAY})"
    if state.daily_pnl_pct <= DAILY_STOP_PCT:
        return False, f"daily stop hit: {state.daily_pnl_pct:.1f}% (limit {DAILY_STOP_PCT}%)"
    if state.cash <= 0 and d.action == "buy":
        return False, "no cash left to buy"

    # Meme-coin / low-quality market checks — applies to every symbol.
    if market.liquidity_usd < MIN_LIQUIDITY_USD:
        return False, f"liquidity ${market.liquidity_usd:,.0f} below ${MIN_LIQUIDITY_USD:,.0f}"
    if market.holders < MIN_HOLDERS:
        return False, f"holders {market.holders} below {MIN_HOLDERS}"
    if market.listed_age_hours < MIN_LISTED_AGE_HOURS:
        return False, f"listed {market.listed_age_hours}h ago (minimum {MIN_LISTED_AGE_HOURS}h)"

    return True, "allowed"
