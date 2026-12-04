# Risk rules — enforced in code (`libs/risk/rules.py`)

These are hard rules, not prompt suggestions. Change them only
after a deliberate, reviewed decision.

| Rule | Value |
|---|---|
| Trading mode | Paper only by default (`PAPER_TRADING=true`) |
| Market | Spot only. No leverage, no futures, no margin |
| Max per trade | Buy: 25% of agent capital. Sell: up to 100% of the holding (closing must be possible) |
| Max trades | 3 per agent per day |
| Stop-loss | -10% from the average entry price (fee included) — the executor sells the whole position, even past the daily trade limit |
| Daily stop | -20% vs the agent's value at the start of the (UTC) day — no new trades that day |
| Min confidence | 0.5 — below this, the decision is rejected |
| Min liquidity | $50,000 |
| Min holders | 500 |
| Min listed age | 1 hour |
| Fee | 0.1% per trade (estimate) |
| Kill switch | `data/STOP` file exists, or `KILL_SWITCH=true` — halts ALL trading immediately |

## Exchange API keys

- Create the key as **trade-only**. Never grant withdrawal permission.
- Live trading requires ALL of: `TRADING_MODE=live`, `PAPER_TRADING=false`,
  `EXCHANGE_API_KEY` present, and a trade-only key.
  `libs/exchange/live.py` refuses otherwise.
- `TRADING_MODE=sandbox` uses Binance demo/testnet keys — fake money.
- Paper mode ignores exchange keys entirely.

## LLM budget

- Each LLM agent has `MONTHLY_LLM_BUDGET_USD` (default $3). When reached,
  it holds until the next month. API costs are subtracted from its P&L.

## Kill switch

```sh
touch data/STOP    # halt everything now
rm data/STOP       # resume (only after checking why it was stopped)
```

## Meme coins (week 3 only)

- Separate £5/agent budget, never the main £25.
- Same liquidity / holders / age rules above, plus:
  no coin up >50% in the last hour (do not chase the top).
- A meme coin can lose 20-30% in days. Assume the £5 can go to zero.

## Honest warning

A video claiming $64 → $6,281 overnight is not a target.
It is a cherry-picked, unverified claim. This desk measures
profit **after fees**, drawdown and win rate over 4 weeks —
that is the only honest comparison.
