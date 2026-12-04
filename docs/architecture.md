# Architecture

## Goal

A 24/7 multi-agent crypto trading desk to fairly compare Claude,
Grok, ChatGPT, Muse (Meta, planned) and a rule-based baseline. £25 per agent, £100 total,
spot only, no leverage. Paper trading first.

## Services (docker-compose)

```
ingest ──► data/prices.json ──► brain ──► data/decisions.json ──► executor ──► data/state.json
   │                              │                                  │
   └─ CCXT / DexScreener          └─ Claude + Grok (X search)         └─ PaperExchange (default)
      every 15 min                   OpenAI / xAI stubs                 risk filter first
   postgres (prices, trades, decisions — wired in compose; apps currently
   use data/*.json files so the desk runs without a DB, DB use is a week-2 step)
dashboard ──► reads data/state.json + data/prices.json (Streamlit, :8501)
```

## Data flow

1. **Ingest** fetches BTC/ETH/SOL prices (CCXT/Binance) every 15 minutes,
   writes `prices.json` and appends to `price_history.jsonl`. No network →
   deterministic sample data, so the dashboard still works.
2. **Brain** (every 15 min) first does a free check: has any price moved
   ≥ `SIGNAL_MOVE_PCT` since the last LLM decision (and is it ≥ 1 h since
   then, or ≥ 24 h of silence)? Only then are the LLM agents asked — all
   with the same trigger and the same prompt, so the comparison is fair.
   Each agent answers for all symbols in one call, in a fixed JSON schema.
   Claude screens with Haiku 5.5 and confirms with Sonnet 5.5 only when
   the screen wants to trade. Each LLM agent has a monthly budget; every
   call's cost is logged. The DCA baseline runs every time (no LLM).
   Claude can add web news (Exa); Grok searches X itself. Optional X
   watcher: every hour Grok checks the watched accounts; a strong alert
   starts a round for every agent, but only Grok sees the posts (so
   information and timing effects can be told apart).
   Output: `decisions.json` with a unique `batch_id`.
3. **Executor** (every 5 min): new day → reset counters; revalue holdings;
   stop-loss sells; then the latest batch, **once** (batch ids are
   remembered). Every decision goes through `check_decision`; rejections
   are logged to `rejected.jsonl`, never silently shrunk. Trades go to
   `trades.jsonl`. State is written atomically.
4. **Dashboard** shows NET P&L (after exchange fees and API costs) per
   agent next to the DCA baseline and buy & hold, plus drawdown, LLM
   spend vs budget, holdings, trades and rejections.

All balances are in USDT (the quote currency); the £ budget is converted
once with `USD_PER_GBP`. API costs are in USD ≈ USDT.

## Why this shape

- The LLM never touches money directly. The risk filter is code,
  in the executor, and is unit-tested.
- Each service can die and restart independently (Docker
  `restart: unless-stopped` for long-running services).
- Everything is logged with a timestamp, so results are measurable:
  profit after fees, drawdown, win rate, average win/loss, total fees.
  See the comparison tracker:
  `~/workspace/your_files/crypto-trading-bot-comparison.md`

## What is NOT here yet

- Postgres writes from the apps (compose provides the DB; apps use
  JSON files first — migrate in week 2).
- OpenAI (ChatGPT) and Meta (Muse) agents (ChatGPT is a stub that holds; Muse is not started).
- Copy-trade import (Binance Copy Trading history) — see docs/proposals.
- Real liquidity / holder data (ingest still assumes safe values for
  BTC/ETH/SOL; needed before any meme coin is allowed).
- Telegram alerts and Sentry (week 3).
- Backtesting over 3-6 months of history (week 2, before any real money).
