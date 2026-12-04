import json
from pathlib import Path


def write_prices(data_dir: Path, prices: dict[str, float]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "prices.json").write_text(json.dumps(
        {s: {"symbol": s, "price": p, "change_24h_pct": 0.0} for s, p in prices.items()}))


def write_batch(data_dir: Path, batch_id: str, decisions: list[dict]) -> None:
    (data_dir / "decisions.json").write_text(json.dumps({"batch_id": batch_id, "decisions": decisions}))


def buy(agent="claude", symbol="BTC/USDT", pct=20, conf=0.8):
    return {"agent": agent, "action": "buy", "symbol": symbol, "amount_pct": pct,
            "reason": "test", "confidence": conf}


def sell(agent="claude", symbol="BTC/USDT", pct=100, conf=0.8):
    return {"agent": agent, "action": "sell", "symbol": symbol, "amount_pct": pct,
            "reason": "test", "confidence": conf}
