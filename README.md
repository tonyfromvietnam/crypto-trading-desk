# Crypto Trading Desk

> **Tiếng Việt:** Hệ thống trade coin tự động 24/7, nhiều agent AI chạy song song để so sánh công bằng Claude vs Grok vs ChatGPT vs Muse (Meta) vs Baseline theo quy tắc. Vốn test £100, mỗi agent £25, spot only, không đòn bẩy. **Paper trading trước, không tiền thật mặc định.**
>
> **English:** A 24/7 multi-agent crypto trading desk that fairly compares Claude, Grok, ChatGPT, Muse (Meta) and a rule-based baseline. £100 test capital, £25 per agent, spot only, no leverage. **Paper trading first — no real money by default.**

## Goal / Mục tiêu

Test, in the same conditions, which agent makes better decisions — not to get rich overnight. Measure profit **after fees**, drawdown, win rate, and total fees over 4 weeks, then keep only the best 1-2 agents.

Inspired by the "Grok Bot Trading Desk" video (12 agents, Solana meme coins, a claimed $64 → $6,281 overnight). That claim is unverified and not a target — this desk is built to measure honestly instead.

## Architecture / Kiến trúc

```
ingest ──► prices.json + price_history ──► brain ──► decisions.json ──► executor ──► state.json + trades.jsonl
  CCXT, every 15 min        LLMs only when a price moved      risk filter, stop-loss → paper / sandbox / live
dashboard (Streamlit :8501) ──► NET P&L after exchange fees AND API costs, vs DCA baseline and buy & hold
```

### Agents

| Agent | Status | Edge it is testing |
|---|---|---|
| `claude` | implemented | price data + **web news via Exa** (optional `EXA_API_KEY`); Haiku 5.5 screen → Sonnet 5.5 confirm |
| `grok` | implemented | **live posts on X** via xAI `x_search`, from accounts in `GROK_X_HANDLES` ([suggested list](docs/proposals/x-accounts.md)). An hourly **X watcher** can trigger a decision round for every agent — only Grok sees the posts. Posts used are logged with each trade. |
| `chatgpt` | stub (holds) | — |
| `muse` (Meta) | planned | Meta Model API offers web search; no Facebook data access found so far |
| `baseline` | implemented | none: DCA into BTC, no LLM — the bar to beat |

### Keeping costs below profit / Giữ chi phí thấp hơn lợi nhuận

| Cost | How it is kept small |
|---|---|
| LLM API | Called only when a price moved ≥ `SIGNAL_MOVE_PCT` (3%), at most hourly, at least daily. All coins in **one** call. Cheap screen (Claude Haiku 5.5) first; the stronger model (Claude Sonnet 5.5) only when the screen wants to trade. Hard monthly budget per agent (`MONTHLY_LLM_BUDGET_USD`, $3) — then it holds. Every call is logged in `data/llm_costs.jsonl`. |
| Exchange fees | 0.1% per trade, counted in every P&L. Max 3 trades/day/agent. |
| Honest scoring | The dashboard subtracts API costs from P&L, and compares every agent with a **DCA baseline** (no LLM) and **buy & hold** BTC. An AI agent is only worth it if it beats both after all costs. |

See [docs/architecture.md](docs/architecture.md) and [docs/risk-rules.md](docs/risk-rules.md). Next-step ideas (draft, not built): [docs/proposals/next-steps-draft.md](docs/proposals/next-steps-draft.md).

## Hard risk rules / Luật rủi ro (in code, not just prompts)

- Spot only, no leverage / futures
- Max 25% of agent capital per trade, max 3 trades/day/agent
- Stop-loss -10% per position (sold automatically), daily stop -20% halts that agent's new trades
- No coin with liquidity <$50k, holders <500, or listed <1 hour
- Kill switch: `touch data/STOP` halts all trading immediately
- Exchange API key must be **trade-only, never withdrawal**

## How to run / Cách chạy

```sh
# 1. Paper trading 24/7, no keys needed — sample data fallback
cp .env.example .env
docker compose up --build
# Dashboard: http://localhost:8501

# 2. Without Docker (local, paper mode)
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m apps.ingest.main --once
python -m apps.brain.main --once        # add --force to call LLMs without a price signal
python -m apps.executor.main --once
streamlit run apps/dashboard/app.py

# 3. Tests
pytest -q
```

**24/7 on a server:** step-by-step VPS guide (Vietnamese) — [docs/deploy-vps.md](docs/deploy-vps.md).
Vercel / serverless hosting does not work: the desk needs always-on workers, a Streamlit server and a persistent `data/` folder.

With no API keys, the LLM agents hold, the DCA baseline still trades (paper), and ingest falls back to sample prices — so the dashboard always works.

## Modes / Chế độ

| `TRADING_MODE` | Money | Needs |
|---|---|---|
| `paper` (default) | none | nothing |
| `sandbox` | fake, on Binance's demo/testnet | a key made on demo.binance.com (`EXCHANGE_SANDBOX=demo`) or testnet.binance.vision (`test`) |
| `live` | **real** | `TRADING_MODE=live` **and** `PAPER_TRADING=false` and a trade-only key |

## To go live (only after 2+ weeks of paper trading)

1. Paper-trade 2+ weeks. An AI agent must beat the DCA baseline **after** API costs.
2. Run 1+ week in `sandbox` mode to test real order handling (min order size, rounding) with fake money.
3. Create a real exchange API key with **trade-only** permission, never withdrawal.
4. Set `TRADING_MODE=live` and `PAPER_TRADING=false`, add the key.
5. Start with £25 on one agent only.

## Comparison tracker / Bảng so sánh

Fill in weekly results here (do not edit the tracker from this repo):

[Crypto trading bot comparison](../your_files/crypto-trading-bot-comparison.md)
— `~/workspace/your_files/crypto-trading-bot-comparison.md`

## Roadmap / Lộ trình 4-6 tuần

| Week | What |
|---|---|
| 1 | Repo, Docker, ingest, dashboard, paper trading, backtest setup |
| 2 | 1 Claude agent, paper trading, backtest 3 months |
| 3 | Risk filter + kill switch + Telegram, real £25 on one agent |
| 4 | AI agents (Claude / Grok / ChatGPT / Muse) + Baseline, same rules |
| 5 | Small Solana meme test, £5/agent, strict coin filters |
| 6 | Final report, keep best 1-2 agents, clean repo, 2-min demo video |

## Risk warning / Cảnh báo rủi ro

Crypto is volatile. Meme coins can lose 20-30% in days. Fees eat small capital fast. The £100 test capital should be treated as tuition — assume it can be lost in full. This is not investment advice.

## Repo structure

```
crypto-trading-desk/
  apps/ingest/     CCXT + DexScreener, every 15 min, sample fallback
  apps/brain/      signal-gated LLM calls, one batch per run
  apps/executor/   stop-loss, risk filter, each batch once, state saved
  apps/dashboard/  Streamlit: net P&L after fees + API costs, vs baseline
  libs/risk/       hard risk rules, tested
  libs/exchange/   paper exchange + CCXT (sandbox / live)
  libs/llm/        Claude (screen + confirm), DCA baseline, OpenAI / xAI stubs, cost ledger
  libs/store.py    atomic state + append-only history files
  libs/config.py   settings from .env
  tests/           pytest: risk, fees, parsing, state, costs, brain, baseline, modes
  docs/            architecture.md, risk-rules.md
  scripts/         simulate.py — 5-day paper simulation
  docker-compose.yml  postgres, ingest, brain, executor, dashboard
```
