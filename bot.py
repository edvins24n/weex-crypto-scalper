
import os
import requests

BASE = "https://api-contract.weex.com"
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

def api(path, params=None):
    r = requests.get(BASE + path, params=params, timeout=20)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and data.get("code") not in (None, "00000", 0):
        raise RuntimeError(str(data))
    return data

def send(message):
    r = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": message},
        timeout=20
    )
    r.raise_for_status()

def ema(values, period):
    k = 2 / (period + 1)
    result = values[0]
    for v in values[1:]:
        result = v * k + result * (1-k)
    return result

def rsi(values, period=14):
    changes = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = [max(x, 0) for x in changes[-period:]]
    losses = [max(-x, 0) for x in changes[-period:]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100
    return 100 - 100 / (1 + avg_gain / avg_loss)

def scan(symbol):
    one = api("/capi/v3/market/klines", {
        "symbol": symbol, "interval": "1m", "limit": 100
    })
    five = api("/capi/v3/market/klines", {
        "symbol": symbol, "interval": "5m", "limit": 100
    })

    if len(one) < 60 or len(five) < 60:
        return None

    # Izlaiž pēdējo, nepabeigto sveci
    one = one[:-1]
    five = five[:-1]

    close1 = [float(c[4]) for c in one]
    close5 = [float(c[4]) for c in five]

    e9 = ema(close1[-60:], 9)
    e21 = ema(close1[-60:], 21)
    e20 = ema(close5[-60:], 20)
    e50 = ema(close5[-60:], 50)

    strength = rsi(close1)
    current = close1[-1]

    # Relatīvais apjoms pret iepriekšējām 20 svecēm
    volumes = [float(c[5]) for c in one]
    avg_volume = sum(volumes[-21:-1]) / 20
    rel_volume = volumes[-1] / avg_volume if avg_volume else 0

    # Aptuvens ATR, izmantojot patieso cenu diapazonu
    ranges = []
    for i in range(-14, 0):
        high = float(one[i][2])
        low = float(one[i][3])
        previous = close1[i-1]
        ranges.append(max(high-low, abs(high-previous),
                          abs(low-previous)))
    atr = sum(ranges) / len(ranges)

    bullish = close1[-1] > float(one[-1][1])
    bearish = close1[-1] < float(one[-1][1])

    long_score = sum([
        e9 > e21,
        e20 > e50,
        52 < strength < 68,
        bullish,
        rel_volume >= 1.2
    ])

    short_score = sum([
        e9 < e21,
        e20 < e50,
        32 < strength < 48,
        bearish,
        rel_volume >= 1.2
    ])

    if atr <= 0:
        return None

    if long_score >= 4 and rel_volume >= 1.2:
        direction = "LONG"
        stop = current - 1.5 * atr
        target = current + 2 * atr
        score = long_score

    elif short_score >= 4 and rel_volume >= 1.2:
        direction = "SHORT"
        stop = current + 1.5 * atr
        target = current - 2 * atr
        score = short_score

    else:
        return None

    return (
        f"🚨 WEEX SCALPER SIGNAL\n\n"
        f"Pair: {symbol}\n"
        f"Direction: {direction}\n"
        f"Quality: {score}/5\n"
        f"Entry: {current:.8g}\n"
        f"Stop Loss: {stop:.8g}\n"
        f"Take Profit: {target:.8g}\n"
        f"RSI: {strength:.1f}\n"
        f"Relative volume: {rel_volume:.2f}x\n\n"
        f"⚠️ Testa signāls. Nav garantēta prognoze."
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
        try:
            checked += 1
            result = scan(ticker["symbol"])
            if result:
                send(result)
                signals += 1
        except Exception as e:
            print(f"{ticker.get('symbol')}: {e}")

    print(f"Checked: {checked}, signals: {signals}")

if __name__ == "__main__":
    main()
