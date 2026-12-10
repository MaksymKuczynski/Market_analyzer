from src.crypto_check import analyze_coin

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