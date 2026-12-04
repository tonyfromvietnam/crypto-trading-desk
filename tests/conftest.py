"""Every test runs in paper mode, with no API keys and no kill switch."""
import pytest


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    for var in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY", "EXCHANGE_API_KEY",
                "TRADING_MODE", "PAPER_TRADING", "KILL_SWITCH"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr("libs.risk.rules.KILL_SWITCH_FILE", str(tmp_path / "STOP"))
    # Round numbers for readable tests: £25 at 1.0 USD/£ = 25 USDT.
    monkeypatch.setenv("USD_PER_GBP", "1.0")
    monkeypatch.setenv("AGENT_CAPITAL_GBP", "25")
