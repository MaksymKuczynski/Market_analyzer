from pathlib import Path
from src.crypto_check import (
    analyze_coin,
    export_overview_to_csv,
    simulate_investment,
)

def test_buy_signal_on_pullback() -> None:
    closes = [100.0] * 10 + [98.5, 98.0, 97.5]
    res = analyze_coin(closes, window=10, threshold_pct=1.5)
    assert res["signal"] == "КУПУВАТИ"

def test_sell_signal_on_spike() -> None:
    closes = [100.0] * 10 + [101.0, 102.0, 103.0]
    res = analyze_coin(closes, window=10, threshold_pct=1.5)
    assert res["signal"] == "ПРОДАВАТИ"

def test_wait_signal_near_average() -> None:
    closes = [100.0] * 10 + [100.2, 100.4, 100.5]
    res = analyze_coin(closes, window=10, threshold_pct=1.5)
    assert res["signal"] == "ЧЕКАТИ"

def test_wait_signal_on_sharp_crash() -> None:
    closes = [100.0] * 10 + [98.0, 95.0, 90.0]
    res = analyze_coin(closes, window=10, threshold_pct=1.5)
    assert res["signal"] == "ЧЕКАТИ"

def test_simulate_investment_profit() -> None:
    res = simulate_investment(100.0, current_price=110.0, change_24h_pct=10.0)
    assert round(res["price_24h_ago"], 2) == 100.0
    assert round(res["profit_usdt"], 2) == 10.0

def test_simulate_investment_invalid_amount() -> None:
    try:
        simulate_investment(-50.0, current_price=100.0, change_24h_pct=5.0)
        assert False, "Мала виникнути помилка ValueError"
    except ValueError:
        assert True

def test_export_overview_to_csv(tmp_path: Path) -> None:
    sample_rows = [
        {
            "symbol": "BTCUSDT",
            "price": 65000.0,
            "diff_pct": -1.8,
            "change_24h": -2.1,
            "volatility_pct": 3.4,
            "volume_usdt": 1500000000.0,
            "signal": "КУПУВАТИ",
        }
    ]
    out_file = tmp_path / "report.csv"
    saved = export_overview_to_csv(sample_rows, out_file)
    assert saved.exists()
    content = saved.read_text(encoding="utf-8-sig")
    assert "BTCUSDT" in content
    assert "КУПУВАТИ" in content