# Crypto Trading Desk

> **Tiếng Việt:** Hệ thống trade coin tự động 24/7, nhiều agent AI chạy song song để so sánh công bằng Muse vs Grok vs ChatGPT vs Baseline theo quy tắc. Vốn test £100, mỗi agent £25, spot only, không đòn bẩy. **Paper trading trước, không tiền thật mặc định.**
>
> **English:** A 24/7 multi-agent crypto trading desk that fairly compares Muse, Grok, ChatGPT and a rule-based baseline. £100 test capital, £25 per agent, spot only, no leverage. **Paper trading first — no real money by default.**

## Goal / Mục tiêu

Test, in the same conditions, which agent makes better decisions — not to get rich overnight. Measure profit **after fees**, drawdown, win rate, and total fees over 4 weeks, then keep only the best 1-2 agents.

Inspired by the "Grok Bot Trading Desk" video (12 agents, Solana meme coins, a claimed $64 → $6,281 overnight). That claim is unverified and not a target — this desk is built to measure honestly instead.

## Architecture / Kiến trúc

```
ingest ──► prices.json ──► brain (Muse) ──► decisions.json ──► executor ──► state.json
  CCXT / DexScreener, 15 min     structured JSON                 risk filter → paper trade
dashboard (Streamlit :8501) ──► balances, P&L after fees, drawdown, trades, rejected decisions
```

See [docs/architecture.md](docs/architecture.md) and [docs/risk-rules.md](docs/risk-rules.md).

## Hard risk rules / Luật rủi ro (in code, not just prompts)

- Spot only, no leverage / futures
- Max 25% of agent capital per trade, max 3 trades/day/agent
- Stop-loss -10%, daily stop -20% halts that agent
- No coin with liquidity <$50k, holders <500, or listed <1 hour
- Kill switch: `touch data/STOP` halts all trading immediately
- Exchange API key must be **trade-only, never withdrawal**

## How to run / Cách chạy

```sh
# 1. Paper trading, no keys needed — sample data fallback
cp .env.example .env
docker compose up --build
# Dashboard: http://localhost:8501

# 2. Without Docker (local, paper mode)
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m apps.ingest.main --once
python -m apps.brain.main --once
python -m apps.executor.main --once
python -m scripts.simulate
streamlit run apps/dashboard/app.py

# 3. Tests
pytest -q
```

With no API keys, the brain returns `hold` and ingest uses sample prices — the dashboard still works, and the simulation still runs. That is intentional.

## To go live (only after 2+ weeks of paper trading)

1. Backtest 3-6 months, check profit after fees and drawdown.
2. Create an exchange API key with **trade-only** permission, never withdrawal.
3. Set `PAPER_TRADING=false` in `.env` and add the key.
4. Start with £25 on one agent only.

## Comparison tracker / Bảng so sánh

Fill in weekly results here (do not edit the tracker from this repo):

[Crypto trading bot comparison](../your_files/crypto-trading-bot-comparison.md)
— `~/workspace/your_files/crypto-trading-bot-comparison.md`

## Roadmap / Lộ trình 4-6 tuần

| Week | What |
|---|---|
| 1 | Repo, Docker, ingest, dashboard, paper trading, backtest setup |
| 2 | 1 Muse agent, paper trading, backtest 3 months |
| 3 | Risk filter + kill switch + Telegram, real £25 on one agent |
| 4 | 3 agents (Muse / Grok / ChatGPT) + Baseline, same rules |
| 5 | Small Solana meme test, £5/agent, strict coin filters |
| 6 | Final report, keep best 1-2 agents, clean repo, 2-min demo video |

## Risk warning / Cảnh báo rủi ro

Crypto is volatile. Meme coins can lose 20-30% in days. Fees eat small capital fast. The £100 test capital should be treated as tuition — assume it can be lost in full. This is not investment advice.

## Repo structure

```
crypto-trading-desk/
  apps/ingest/     CCXT + DexScreener, every 15 min, sample fallback
  apps/brain/      Muse agent, structured JSON decisions
  apps/executor/   risk filter, then paper trades only
  apps/dashboard/  Streamlit: balances, P&L, drawdown, trades
  libs/risk/       hard risk rules, tested
  libs/exchange/   CCXT wrapper + paper exchange
  libs/llm/        Muse client + OpenAI / xAI stubs
  tests/           pytest: risk, fees, JSON parsing
  docs/            architecture.md, risk-rules.md
  scripts/         simulate.py — 5-day paper simulation
  docker-compose.yml  postgres, ingest, brain, executor, dashboard
```
