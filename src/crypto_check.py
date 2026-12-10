import json
import os
from urllib.error import URLError
from urllib.request import urlopen

DEFAULT_SYMBOL = os.getenv("CRYPTO_SYMBOL", "BTCUSDT")
CANDIDATES = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "LINKUSDT", "AVAXUSDT"]

def fetch_json(url: str):
    with urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get_recent_closes(symbol: str, limit: int = 15, interval: str = "1h") -> list[float]:
    """Тягне останні ціни закриття свічок одразу з публічного API Binance."""
    pair = symbol.upper()
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={pair}&interval={interval}&limit={limit}"
    klines = fetch_json(url)
    closes = [float(candle[4]) for candle in klines]
    if len(closes) < 5:
        raise ValueError("Недостатньо ринкових даних для аналізу")
    return closes

def analyze_coin(closes: list[float], window: int = 10, threshold_pct: float = 1.5) -> dict:
    """Рахує сигнал за реальними свічками з біржі без збереження локальної історії."""
    current_price = closes[-1]
    prev_closes = closes[-(window + 1) : -1]
    avg_price = sum(prev_closes) / len(prev_closes)
    diff_pct = (current_price - avg_price) / avg_price * 100

    short_change_pct = (closes[-1] - closes[-4]) / closes[-4] * 100

    if diff_pct <= -threshold_pct and short_change_pct > -5.0:
        signal = "КУПУВАТИ"
        reason = f"Відкат нижче середнього ({avg_price:.2f}) на {abs(diff_pct):.2f}% без сильного обвалу."
    elif diff_pct >= threshold_pct:
        signal = "ПРОДАВАТИ"
        reason = f"Ціна вища за середнє ({avg_price:.2f}) на {diff_pct:.2f}%."
    else:
        signal = "ЧЕКАТИ"
        reason = f"Ціна біля середнього ({avg_price:.2f}), відхилення {diff_pct:+.2f}%."

    return {
        "price": current_price,
        "avg": avg_price,
        "diff_pct": diff_pct,
        "short_change_pct": short_change_pct,
        "signal": signal,
        "reason": reason,
    }

def get_recommended_coins(symbols: list[str] = CANDIDATES) -> list[tuple[str, dict]]:
    """Перевіряє список монет по живих даних біржі та повертає рекомендовані до покупки."""
    recommended: list[tuple[str, dict]] = []
    for sym in symbols:
        try:
            closes = get_recent_closes(sym)
            res = analyze_coin(closes)
            if res["signal"] == "КУПУВАТИ":
                recommended.append((sym, res))
        except (URLError, TimeoutError, KeyError, ValueError, IndexError):
            continue

    recommended.sort(key=lambda item: item[1]["diff_pct"])
    return recommended

def main() -> None:
    user_symbol = input(f"Введи монету (наприклад ETHUSDT) [Enter для {DEFAULT_SYMBOL}]: ").strip().upper()
    symbol = user_symbol or DEFAULT_SYMBOL.upper()

    try:
        closes = get_recent_closes(symbol)
        result = analyze_coin(closes)
    except (URLError, TimeoutError, KeyError, ValueError, IndexError) as exc:
        print(f"Помилка при отриманні даних для {symbol}: {exc}")
        return

    print(f"\n--- Аналіз {symbol} ---")
    print(f"Поточна ціна: {result['price']:.4f}")
    print(f"Середнє за попередні свічки: {result['avg']:.4f} ({result['diff_pct']:+.2f}%)")
    print(f"Зміна за останні 3 год: {result['short_change_pct']:+.2f}%")
    print(f"Сигнал: {result['signal']}")
    print(f"Пояснення: {result['reason']}")

    print("\n--- Рекомендовані до покупки зараз ---")
    recs = get_recommended_coins()
    if not recs:
        print("За поточним алгоритмом зараз немає монет із сигналом КУПУВАТИ (краще ЧЕКАТИ).")
    else:
        for sym, info in recs:
            print(f"* {sym}: ціна {info['price']:.4f}, нижче середнього на {abs(info['diff_pct']):.2f}%")

if __name__ == "__main__":
    main()