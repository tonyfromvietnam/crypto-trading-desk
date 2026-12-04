# Architecture

## Goal

A 24/7 multi-agent crypto trading desk to fairly compare Muse,
Grok, ChatGPT and a rule-based baseline. £25 per agent, £100 total,
spot only, no leverage. Paper trading first.

## Services (docker-compose)

```
ingest ──► data/prices.json ──► brain ──► data/decisions.json ──► executor ──► data/state.json
   │                              │                                  │
   └─ CCXT / DexScreener          └─ Muse API (primary)              └─ PaperExchange (default)
      every 15 min                   OpenAI / xAI stubs                 risk filter first
   postgres (prices, trades, decisions — wired in compose; apps currently
   use data/*.json files so the desk runs without a DB, DB use is a week-2 step)
dashboard ──► reads data/state.json + data/prices.json (Streamlit, :8501)
```

## Data flow

1. **Ingest** fetches BTC/ETH/SOL prices (CCXT/Binance), Solana meme
   data via DexScreener, every 15 minutes. No key / no network →
   deterministic sample data, so the dashboard still works.
2. **Brain** asks one LLM agent per symbol for a structured JSON
   decision `{action, symbol, amount_pct, reason, confidence}`.
   Same prompt for every agent, so the comparison is fair.
   LLM failure → hold, never trade blind.
3. **Executor** checks every decision with `libs/risk/check_decision`.
   Rejected decisions are logged, never silently shrunk.
   Allowed trades run on `PaperExchange` (in-memory, £25/agent).
4. **Dashboard** shows balances, P&L after fees, drawdown, trades
   and rejected decisions.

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
- OpenAI / xAI agent implementations (stubs return hold until implemented).
- Telegram alerts and Sentry (week 3).
- Backtesting over 3-6 months of history (week 2, before any real money).
