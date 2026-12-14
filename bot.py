import os
import time
import requests
from datetime import datetime, timezone

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
BASE_URL = "https://api-contract.weex.com"

def send_telegram(message):
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID GitHub secret.")
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    response = requests.post(url, json={"chat_id": CHAT_ID, "text": message}, timeout=20)
    response.raise_for_status()

def main():
    # Safe starter check: confirms the GitHub Actions -> Telegram connection.
    # This project does not place trades and does not request WEEX API credentials.
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    send_telegram(
        "WEEX Crypto Scalper AI — savienojuma tests\n"
        f"Laiks: {stamp}\n"
        "Telegram savienojums darbojas. Pirms tirgus signālu skenēšanas "
        "jāpārbauda WEEX publisko datu API un stratēģijas iestatījumi."
    )

if __name__ == "__main__":
    main()
