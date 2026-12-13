import csv
import json
import os
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

DEFAULT_SYMBOL = os.getenv("CRYPTO_SYMBOL", "BTCUSDT")
WATCHLIST = [
    "BTCUSDT",
    "ETHUSDT",
    "SOLUSDT",
    "BNBUSDT",
    "XRPUSDT",
    "ADAUSDT",
    "LINKUSDT",
    "AVAXUSDT",
]
VALID_INTERVALS = ("15m", "1h", "4h", "1d")

def fetch_json(url: str):
    """Виконує GET-запит до публічного API біржі та повертає JSON."""
    with urlopen(url, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))

def get_recent_closes(symbol: str, limit: int = 15, interval: str = "1h") -> list[float]:
    """Тягне ціни закриття свічок для обраної торгової пари та таймфрейму."""
    pair = symbol.strip().upper()
    tf = interval if interval in VALID_INTERVALS else "1h"
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={pair}&interval={tf}&limit={limit}"
    klines = fetch_json(url)
    closes = [float(candle[4]) for candle in klines]
    if len(closes) < 5:
        raise ValueError("Недостатньо ринкових даних для аналізу")
    return closes

def get_24h_stats(symbol: str) -> dict:
    """Отримує 24-годинну статистику монети (зміна %, мін/макс за добу, обсяг)."""
    pair = symbol.strip().upper()
    url = f"https://data-api.binance.vision/api/v3/ticker/24hr?symbol={pair}"
    data = fetch_json(url)
    last_price = float(data["lastPrice"])
    high_24h = float(data["highPrice"])
    low_24h = float(data["lowPrice"])
    change_24h = float(data["priceChangePercent"])
    volume_usdt = float(data["quoteVolume"])
    volatility_pct = ((high_24h - low_24h) / low_24h * 100) if low_24h > 0 else 0.0
    return {
        "symbol": pair,
        "last_price": last_price,
        "high_24h": high_24h,
        "low_24h": low_24h,
        "change_24h": change_24h,
        "volume_usdt": volume_usdt,
        "volatility_pct": volatility_pct,
    }

def analyze_coin(closes: list[float], window: int = 10, threshold_pct: float = 1.5) -> dict:
    """Аналізує рух ціни за свічками та визначає сигнал (КУПУВАТИ / ПРОДАВАТИ / ЧЕКАТИ)."""
    current_price = closes[-1]
    prev_closes = closes[-(window + 1) : -1]
    avg_price = sum(prev_closes) / len(prev_closes)
    diff_pct = (current_price - avg_price) / avg_price * 100
    short_change_pct = (closes[-1] - closes[-4]) / closes[-4] * 100

    if diff_pct <= -threshold_pct and short_change_pct > -5.0:
        signal = "КУПУВАТИ"
        reason = f"Відкат нижче середнього ({avg_price:.4f}) на {abs(diff_pct):.2f}% без різкого обвалу."
    elif diff_pct >= threshold_pct:
        signal = "ПРОДАВАТИ"
        reason = f"Ціна вища за середнє ({avg_price:.4f}) на {diff_pct:.2f}%."
    else:
        signal = "ЧЕКАТИ"
        reason = f"Ціна біля середнього ({avg_price:.4f}), відхилення {diff_pct:+.2f}%."

    return {
        "price": current_price,
        "avg": avg_price,
        "diff_pct": diff_pct,
        "short_change_pct": short_change_pct,
        "signal": signal,
        "reason": reason,
    }

def simulate_investment(amount_usdt: float, current_price: float, change_24h_pct: float) -> dict:
    """Рахує потенційну кількість монет та результат, якби вхід відбувся 24 год тому."""
    if amount_usdt <= 0 or current_price <= 0:
        raise ValueError("Сума інвестиції та ціна мають бути більшими за нуль")

    coins_now = amount_usdt / current_price
    factor = 1 + (change_24h_pct / 100)
    price_24h_ago = current_price / factor if factor > 0 else current_price
    coins_24h_ago = amount_usdt / price_24h_ago
    value_now_if_bought_24h_ago = coins_24h_ago * current_price
    profit_usdt = value_now_if_bought_24h_ago - amount_usdt

    return {
        "amount_usdt": amount_usdt,
        "coins_now": coins_now,
        "price_24h_ago": price_24h_ago,
        "value_now": value_now_if_bought_24h_ago,
        "profit_usdt": profit_usdt,
        "profit_pct": change_24h_pct,
    }

def build_market_overview(symbols: list[str] = WATCHLIST, interval: str = "1h") -> list[dict]:
    """Збирає зведену таблицю стану ринку для списку популярних монет."""
    rows: list[dict] = []
    for sym in symbols:
        try:
            closes = get_recent_closes(sym, interval=interval)
            analysis = analyze_coin(closes)
            stats = get_24h_stats(sym)
            rows.append(
                {
                    "symbol": sym,
                    "price": analysis["price"],
                    "diff_pct": analysis["diff_pct"],
                    "change_24h": stats["change_24h"],
                    "volatility_pct": stats["volatility_pct"],
                    "volume_usdt": stats["volume_usdt"],
                    "signal": analysis["signal"],
                    "reason": analysis["reason"],
                }
            )
        except (URLError, TimeoutError, KeyError, ValueError, IndexError):
            continue
    return rows

def export_overview_to_csv(rows: list[dict], filepath: Path = Path("data/market_report.csv")) -> Path:
    """Експортує результати огляду ринку у CSV-файл (зручно відкривати в Excel)."""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "timestamp",
        "symbol",
        "price",
        "diff_from_avg_pct",
        "change_24h_pct",
        "volatility_24h_pct",
        "volume_24h_usdt",
        "signal",
    ]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with filepath.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "timestamp": now_str,
                    "symbol": r["symbol"],
                    "price": f"{r['price']:.4f}",
                    "diff_from_avg_pct": f"{r['diff_pct']:+.2f}",
                    "change_24h_pct": f"{r['change_24h']:+.2f}",
                    "volatility_24h_pct": f"{r['volatility_pct']:.2f}",
                    "volume_24h_usdt": f"{r['volume_usdt']:.0f}",
                    "signal": r["signal"],
                }
            )
    return filepath

def handle_single_coin() -> None:
    symbol = input(f"Введи монету (наприклад ETHUSDT) [Enter для {DEFAULT_SYMBOL}]: ").strip().upper()
    symbol = symbol or DEFAULT_SYMBOL.upper()
    tf = input("Таймфрейм (15m / 1h / 4h / 1d) [Enter для 1h]: ").strip().lower() or "1h"

    try:
        closes = get_recent_closes(symbol, interval=tf)
        res = analyze_coin(closes)
        stats = get_24h_stats(symbol)
    except (URLError, TimeoutError, KeyError, ValueError, IndexError) as exc:
        print(f"Не вдалося отримати дані для {symbol}: {exc}")
        return

    print(f"\n=== Детальний аналіз {symbol} (таймфрейм {tf}) ===")
    print(f"Поточна ціна:         {res['price']:.4f} USDT")
    print(f"Середнє за 10 свічок: {res['avg']:.4f} USDT ({res['diff_pct']:+.2f}%)")
    print(f"Імпульс за 3 свічки:  {res['short_change_pct']:+.2f}%")
    print(f"Діапазон за 24 год:   {stats['low_24h']:.4f} — {stats['high_24h']:.4f} (волатильність {stats['volatility_pct']:.2f}%)")
    print(f"Зміна за 24 год:      {stats['change_24h']:+.2f}%")
    print(f"Сигнал:               {res['signal']}")
    print(f"Пояснення:            {res['reason']}")

def handle_market_overview(export_csv: bool = False) -> None:
    print("\nЗавантаження даних ринку з біржі...")
    rows = build_market_overview()
    if not rows:
        print("Не вдалося завантажити дані ринку.")
        return

    print(f"\n{'Пара':<10} | {'Ціна':>11} | {'Від серед.':>10} | {'24h %':>8} | {'Волат. %':>8} | {'Сигнал':<10}")
    print("-" * 70)
    for r in rows:
        print(
            f"{r['symbol']:<10} | {r['price']:>11.4f} | {r['diff_pct']:>+9.2f}% | "
            f"{r['change_24h']:>+7.2f}% | {r['volatility_pct']:>7.2f}% | {r['signal']:<10}"
        )

    if export_csv:
        saved_path = export_overview_to_csv(rows)
        print(f"\nЗвіт збережено у файл: {saved_path}")

def handle_recommendations() -> None:
    print("\nСканування монет на наявність торгових сигналів...")
    rows = build_market_overview()
    buy_list = sorted([r for r in rows if r["signal"] == "КУПУВАТИ"], key=lambda x: x["diff_pct"])
    sell_list = sorted([r for r in rows if r["signal"] == "ПРОДАВАТИ"], key=lambda x: x["diff_pct"], reverse=True)

    print("\n--- Рекомендовані до покупки (сигнал КУПУВАТИ) ---")
    if not buy_list:
        print("Зараз немає монет із вигідним відкатом — краще зачекати.")
    else:
        for r in buy_list:
            print(f"* {r['symbol']}: ціна {r['price']:.4f}, нижче середнього на {abs(r['diff_pct']):.2f}%")

    print("\n--- Перегріті монети (сигнал ПРОДАВАТИ) ---")
    if not sell_list:
        print("Перегрітих монет зі списку зараз немає.")
    else:
        for r in sell_list:
            print(f"* {r['symbol']}: ціна {r['price']:.4f}, вище середнього на {r['diff_pct']:.2f}%")

def handle_simulator() -> None:
    symbol = input(f"Монета для розрахунку [Enter для {DEFAULT_SYMBOL}]: ").strip().upper() or DEFAULT_SYMBOL.upper()
    raw_amount = input("Сума інвестиції в USDT [Enter для 100]: ").strip() or "100"
    try:
        amount = float(raw_amount)
        stats = get_24h_stats(symbol)
        sim = simulate_investment(amount, stats["last_price"], stats["change_24h"])
    except (URLError, TimeoutError, KeyError, ValueError) as exc:
        print(f"Помилка розрахунку: {exc}")
        return

    print(f"\n=== Симулятор інвестиції в {symbol} ===")
    print(f"Сума вкладення:              {sim['amount_usdt']:.2f} USDT")
    print(f"За поточною ціною отримаєте: {sim['coins_now']:.6f} {symbol.replace('USDT', '')}")
    print(f"Якби купили 24 год тому (по {sim['price_24h_ago']:.4f}):")
    print(f"  Поточна вартість пакета:   {sim['value_now']:.2f} USDT")
    print(f"  Результат за добу:         {sim['profit_usdt']:+.2f} USDT ({sim['profit_pct']:+.2f}%)")

def main() -> None:
    while True:
        print("\n================ CRYPTO MARKET ANALYZER ================")
        print("1. Аналіз обраної монети (з вибором таймфрейму)")
        print("2. Огляд ринку (таблиця по популярних монетах)")
        print("3. Рекомендовані монети до покупки / продажу")
        print("4. Симулятор інвестиції (розрахунок прибутку за 24 год)")
        print("5. Експортувати огляд ринку у CSV-файл")
        print("0. Вихід")

        choice = input("Обери пункт меню: ").strip()
        if choice == "1":
            handle_single_coin()
        elif choice == "2":
            handle_market_overview(export_csv=False)
        elif choice == "3":
            handle_recommendations()
        elif choice == "4":
            handle_simulator()
        elif choice == "5":
            handle_market_overview(export_csv=True)
        elif choice == "0":
            print("Роботу завершено.")
            break
        else:
            print("Невідомий пункт меню, спробуй ще раз.")

if __name__ == "__main__":
    main()