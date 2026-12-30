"""R Convert Crypto — Telegram bot webhook (Vercel serverless, stdlib only).

Env vars required in Vercel project settings:
  TELEGRAM_BOT_TOKEN      token from @BotFather
  TELEGRAM_WEBHOOK_SECRET random string, also passed to setWebhook as secret_token

User flow:
  /start            -> menu + contoh
  "0.5 BTC"         -> konversi ke USDT, IDR, EUR (harga live)
  "100000 SHIB"     -> sama, token apa pun yang ada pair USDT di Binance
  "/convert 2 ETH"  -> sama
  "BTC"             -> harga 1 BTC
Harga token: Binance public data API. Kurs IDR: Indodax USDT/IDR.
Kurs EUR: Binance EURUSDT.
"""
import json
import os
import re
import urllib.request
from http.server import BaseHTTPRequestHandler

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
SITE = "https://rconvertofficial.my.id"

POPULAR = ["BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "SHIB", "PEPE", "SUI", "LINK"]


def http_get_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "RConvertBot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def tg(method, payload):
    if not BOT_TOKEN:
        return None
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{BOT_TOKEN}/{method}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def fmt(n, decimals=2):
    if n is None:
        return "-"
    if decimals == 0:
        s = f"{n:,.0f}"
    elif abs(n) >= 1000:
        s = f"{n:,.2f}"
    elif abs(n) >= 1:
        s = f"{n:,.4f}".rstrip("0").rstrip(".")
    elif abs(n) >= 0.0001:
        s = f"{n:.6f}".rstrip("0").rstrip(".")
    else:
        s = f"{n:.10f}".rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def token_price_usdt(symbol):
    """Return (last_price, change_pct_24h) or None."""
    if symbol in ("USDT", "USD"):
        return 1.0, 0.0
    pair = symbol + "USDT"
    try:
        d = http_get_json(
            f"https://data-api.binance.vision/api/v3/ticker/24hr?symbol={pair}"
        )
        return float(d["lastPrice"]), float(d["priceChangePercent"])
    except Exception:
        return None


def usdt_idr():
    try:
        d = http_get_json("https://indodax.com/api/ticker/usdtidr")
        return float(d["ticker"]["last"])
    except Exception:
        return None


def eur_usdt():
    p = token_price_usdt("EUR")
    return p[0] if p else None


def convert_text(amount, symbol):
    got = token_price_usdt(symbol)
    if not got:
        return (
            f"Token {symbol} tidak ditemukan di Binance (pair {symbol}USDT).\n"
            "Coba simbol lain, contoh: 0.5 BTC"
        )
    price, change = got
    usdt = amount * price
    idr_rate = usdt_idr()
    eur_rate = eur_usdt()
    arrow = "▲" if change >= 0 else "▼"
    lines = [
        f"🔄 {fmt(amount, 0) if amount == int(amount) else fmt(amount)} {symbol}",
        "",
        f"💵 USDT: {fmt(usdt)} USDT",
    ]
    if idr_rate:
        lines.append(f"🇮🇩 IDR: Rp{fmt(usdt * idr_rate, 0)}")
    if eur_rate:
        lines.append(f"💶 EUR: €{fmt(usdt / eur_rate)}")
    lines += [
        "",
        f"1 {symbol} = {fmt(price, 8)} USDT ({arrow} {fmt(abs(change))}% 24 jam)",
    ]
    if idr_rate:
        lines.append(f"1 USDT = Rp{fmt(idr_rate, 0)} (Indodax)")
    lines.append(f"\n🌐 {SITE}")
    return "\n".join(lines)


HELP = (
    "🔄 R Convert Crypto\n\n"
    "Kirim jumlah + simbol token, saya konversikan ke USDT, IDR, dan EUR "
    "pakai harga live Binance + kurs Indodax.\n\n"
    "Contoh:\n"
    "• 0.5 BTC\n"
    "• 100000 SHIB\n"
    "• 2 ETH\n"
    "• BTC (harga 1 token)\n\n"
    f"🌐 Versi web: {SITE}"
)


def parse(text):
    """Return (amount, symbol) or None."""
    t = text.strip().upper().replace(",", ".")
    t = re.sub(r"^/CONVERT(@\w+)?\s*", "", t)
    m = re.match(r"^([\d.]+)\s*([A-Z0-9]{2,15})$", t)
    if m:
        try:
            return float(m.group(1)), m.group(2)
        except ValueError:
            return None
    m = re.match(r"^([A-Z0-9]{2,15})\s+([\d.]+)$", t)
    if m:
        try:
            return float(m.group(2)), m.group(1)
        except ValueError:
            return None
    m = re.match(r"^([A-Z0-9]{2,15})$", t)
    if m and m.group(1) not in ("START", "HELP"):
        return 1.0, m.group(1)
    return None


def handle_update(update):
    msg = update.get("message") or update.get("edited_message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    text = (msg.get("text") or "").strip()
    if not chat_id or not text:
        return
    if text.startswith("/start") or text.startswith("/help"):
        tg("sendMessage", {"chat_id": chat_id, "text": HELP})
        return
    parsed = parse(text)
    if not parsed:
        tg(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": "Formatnya: jumlah + simbol token.\nContoh: 0.5 BTC atau 100000 SHIB",
            },
        )
        return
    amount, symbol = parsed
    tg("sendChatAction", {"chat_id": chat_id, "action": "typing"})
    tg("sendMessage", {"chat_id": chat_id, "text": convert_text(amount, symbol)})


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"R Convert Crypto bot webhook OK"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if WEBHOOK_SECRET:
            got = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
            if got != WEBHOOK_SECRET:
                self.send_response(401)
                self.end_headers()
                return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            update = json.loads(raw.decode("utf-8"))
            handle_update(update)
        except Exception:
            pass
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def log_message(self, *args):
        pass
