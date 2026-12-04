"""Unit tests for LLM JSON decision parsing.

The LLM must return structured JSON. Free text must never become a trade.
"""
import pytest

from libs.llm import parse_decision


def test_valid_json_parsed():
    d = parse_decision('{"action": "buy", "symbol": "BTC/USDT", "amount_pct": 10, "reason": "rsi", "confidence": 0.7}')
    assert (d.action, d.symbol, d.amount_pct, d.confidence) == ("buy", "BTC/USDT", 10, 0.7)


def test_json_wrapped_in_text_parsed():
    d = parse_decision('Here is my decision:\n{"action": "hold", "symbol": "ETH/USDT", "amount_pct": 0, "reason": "unsure", "confidence": 0.3}')
    assert d.action == "hold"


def test_oversized_amount_is_preserved_for_rejection():
    # parse_decision must NOT silently clamp 99% to 25% — the risk
    # filter must see the real value and reject it.
    d = parse_decision('{"action": "buy", "symbol": "BTC/USDT", "amount_pct": 99, "reason": "x", "confidence": 0.9}')
    assert d.amount_pct == 99.0


def test_no_json_raises():
    with pytest.raises(ValueError):
        parse_decision("I think we should buy Bitcoin, it looks good.")


def test_invalid_json_raises():
    with pytest.raises(ValueError):
        parse_decision('{"action": "buy", "symbol": ')


def test_missing_field_raises():
    with pytest.raises(ValueError):
        parse_decision('{"action": "buy", "symbol": "BTC/USDT"}')
