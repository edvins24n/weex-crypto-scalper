import os
import requests

BASE = "https://api-contract.weex.com"
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

def api(path, params=None):
    r = requests.get(BASE + path, params=params, timeout=20)
    r.raise_for_status()
    return r.json()

def send(text):
    requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": text},
        timeout=20
    ).raise_for_status()

def ema(values, period):
    k = 2 / (period + 1)
    result = values[0]
    for value in values[1:]:
        result = value * k + result * (1 - k)
    return result

def rsi(values, period=14):
    changes = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = [max(x, 0) for x in changes[-period:]]
    losses = [max(-x, 0) for x in changes[-period:]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100
    return 100 - (100 / (1 + avg_gain / avg_loss))

def scan_symbol(symbol):
    one = api("/capi/v3/market/klines", {
        "symbol": symbol, "interval": "1m", "limit": 100
    })
    five = api("/capi/v3/market/klines", {
        "symbol": symbol, "interval": "5m", "limit": 100
    })

    # Izlaižam pēdējo, vēl nepabeigto sveci
    one = one[:-1]
    five = five[:-1]

    if len(one) < 60 or len(five) < 60:
        return None

    close1 = [float(c[4]) for c in one]
    close5 = [float(c[4]) for c in five]

    e9 = ema(close1[-60:], 9)
    e21 = ema(close1[-60:], 21)
    e20_5 = ema(close5[-60:], 20)
    e50_5 = ema(close5[-60:], 50)
    current = close1[-1]
    strength = rsi(close1)

    ranges = [
        float(c[2]) - float(c[3]) for c in one[-15:]
    ]
    atr = sum(ranges) / len(ranges)

    direction = None

    if e9 > e21 and e20_5 > e50_5 and 50 < strength < 70:
        direction = "LONG"
        stop = current - 1.5 * atr
        target = current + 2 * atr

    elif e9 < e21 and e20_5 < e50_5 and 30 < strength < 50:
        direction = "SHORT"
        stop = current + 1.5 * atr
        target = current - 2 * atr

    if not direction or atr <= 0:
        return None

    return (
        f"🚨 WEEX SCALPER SIGNAL\n\n"
        f"Pair: {symbol}\n"
        f"Direction: {direction}\n"
        f"Entry: {current:.8g}\n"
        f"Stop Loss: {stop:.8g}\n"
        f"Take Profit: {target:.8g}\n"
        f"RSI: {strength:.1f}\n\n"
        f"⚠️ Testa signāls, nevis garantēta prognoze."
    )

def main():
    symbols = api("/capi/v3/market/apiTradingSymbols")
    tickers = api("/capi/v3/market/ticker/24hr")

    allowed = set(symbols)
    liquid = [
        t for t in tickers
        if t.get("symbol") in allowed
        and t.get("symbol", "").endswith("USDT")
        and float(t.get("quoteVolume", 0)) >= 1000000
    ]

    liquid.sort(
        key=lambda t: float(t.get("quoteVolume", 0)),
        reverse=True
    )

    checked = 0
    signals = 0

    for ticker in liquid[:8]:
        symbol = ticker["symbol"]
        checked += 1
        try:
            result = scan_symbol(symbol)
            if result:
                send(result)
                signals += 1
        except Exception as e:
            print(f"{symbol}: {e}")

    print(f"Checked: {checked}, signals: {signals}")

if __name__ == "__main__":
    main()
