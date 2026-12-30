"""R Convert Official — Telegram bot (gaya Kang Convert), Vercel serverless stdlib.

Env: TELEGRAM_BOT_TOKEN, TELEGRAM_WEBHOOK_SECRET
Opsional: BLOB_READ_WRITE_TOKEN (Vercel Blob) untuk simpan /settings per chat.
Tanpa Blob, settings tersimpan di memori instance (reset saat cold start).
"""
import ast
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
BLOB_TOKEN = os.environ.get("BLOB_READ_WRITE_TOKEN", "")
SITE = "https://rconvertofficial.my.id"
WIB = timezone(timedelta(hours=7))

NAMES = {
    "BTC": "Bitcoin", "ETH": "Ethereum", "BNB": "BNB", "SOL": "Solana",
    "XRP": "XRP", "ADA": "Cardano", "DOGE": "Dogecoin", "SHIB": "Shiba Inu",
    "PEPE": "Pepe", "BONK": "Bonk", "SUI": "Sui", "LINK": "Chainlink",
    "TON": "Toncoin", "LTC": "Litecoin", "BCH": "Bitcoin Cash", "EOS": "EOS",
    "XLM": "Stellar", "YFI": "yearn.finance", "USDT": "Tether",
    "USDC": "USD Coin", "TRX": "TRON", "AVAX": "Avalanche", "DOT": "Polkadot",
    "NEAR": "NEAR Protocol", "ARB": "Arbitrum", "OP": "Optimism", "INJ": "Injective",
}
NATIONAL = (
    "aed amd aud azn bdt bhd bob brl byn cad chf cny cup czk dkk dzd egp etb eur "
    "gbp gel hkd huf idr inr irr jpy kgs krw kzt mdl mmk mnt ngn nok nzd omr pln "
    "qar ron rsd rub sar sdg sek sgd thb tjs tmt try uah usd uzs vnd xdr zar"
).split()
CRYPTO_OUT = "bch bnb btc eos eth link ltc sol ton xlm xrp yfi".split()
FUNCS = [
    ("chart", "chart / c"), ("calculator", "calculator"), ("gas", "gwei / gas"),
    ("quote", "quote stickers"), ("evm", "EVM address checker"),
    ("soladdr", "SOL address checker"), ("tz", "time zone converter"),
    ("unix", "unix timestamp converter"),
]
DEFAULTS = {
    "fiat": ["usd", "idr"],
    "crypto": ["eth", "btc", "bnb", "sol"],
    "funcs": [k for k, _ in FUNCS],
    "lang": "id",
}
_mem_settings = {}
_price_cache = {}


def http_json(url, payload=None, headers=None, timeout=8):
    data = json.dumps(payload).encode() if payload is not None else None
    h = {"User-Agent": "RConvertBot/2.0"}
    if data:
        h["Content-Type"] = "application/json"
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def tg(method, payload):
    if not BOT_TOKEN:
        return None
    try:
        return http_json(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", payload)
    except Exception:
        return None


def load_settings(chat_id):
    if chat_id in _mem_settings:
        return _mem_settings[chat_id]
    s = None
    if BLOB_TOKEN:
        try:
            lst = http_json(
                "https://blob.vercel-storage.com/?prefix="
                + urllib.parse.quote(f"rconvert-settings/{chat_id}.json"),
                headers={"Authorization": f"Bearer {BLOB_TOKEN}"},
            )
            blobs = lst.get("blobs") or []
            if blobs:
                s = http_json(blobs[0]["url"])
        except Exception:
            s = None
    if not isinstance(s, dict):
        s = json.loads(json.dumps(DEFAULTS))
    for k, v in DEFAULTS.items():
        s.setdefault(k, json.loads(json.dumps(v)))
    _mem_settings[chat_id] = s
    return s


def save_settings(chat_id, s):
    _mem_settings[chat_id] = s
    if BLOB_TOKEN:
        try:
            req = urllib.request.Request(
                f"https://blob.vercel-storage.com/rconvert-settings/{chat_id}.json",
                data=json.dumps(s).encode(),
                method="PUT",
                headers={
                    "Authorization": f"Bearer {BLOB_TOKEN}",
                    "x-api-version": "7",
                    "x-add-random-suffix": "0",
                    "x-allow-overwrite": "1",
                    "Content-Type": "application/json",
                },
            )
            urllib.request.urlopen(req, timeout=8).read()
        except Exception:
            pass


def price_usdt(symbol):
    symbol = symbol.upper()
    if symbol in ("USDT", "USD"):
        return 1.0
    now = time.time()
    hit = _price_cache.get(symbol)
    if hit and now - hit[1] < 20:
        return hit[0]
    try:
        d = http_json(
            f"https://data-api.binance.vision/api/v3/ticker/price?symbol={symbol}USDT"
        )
        p = float(d["price"])
    except Exception:
        return None
    _price_cache[symbol] = (p, now)
    return p


def usdt_idr():
    try:
        return float(http_json("https://indodax.com/api/ticker/usdtidr")["ticker"]["last"])
    except Exception:
        return None


def fiat_per_usd(code):
    code = code.upper()
    if code == "USD":
        return 1.0
    if code == "IDR":
        return usdt_idr()
    if code in ("EUR", "GBP", "JPY", "AUD"):
        p = price_usdt(code)
        return (1.0 / p) if p else None
    try:
        d = http_json("https://open.er-api.com/v6/latest/USD")
        return float(d["rates"][code])
    except Exception:
        return None


def fmt(n):
    if n is None:
        return "-"
    a = abs(n)
    if a >= 100:
        s = f"{n:.1f}" if a < 10000 else f"{n:.0f}"
    elif a >= 1:
        s = f"{n:.5f}"
    elif a >= 0.0001:
        s = f"{n:.6f}"
    else:
        s = f"{n:.8f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def convert_lines(amount, symbol, settings, highlight=None):
    if symbol.lower() in NATIONAL or symbol in ("USD", "IDR", "EUR", "GBP", "JPY"):
        rate = fiat_per_usd(symbol)
        if not rate:
            return None
        usd = amount / rate
        lines = [f"{fmt(amount)} {symbol.lower()}:"]
        for code in settings["fiat"]:
            r = fiat_per_usd(code)
            if r and code.upper() != symbol:
                arrow = " ⬅️⬅️⬅️" if highlight and code == highlight else ""
                lines.append(f"{fmt(usd * r)} {code}{arrow}")
        for code in settings["crypto"]:
            cp = price_usdt(code.upper())
            if cp:
                arrow = " ⬅️⬅️⬅️" if highlight and code == highlight else ""
                lines.append(f"{fmt(usd / cp)} {code}{arrow}")
        return lines
    p = price_usdt(symbol)
    if p is None:
        return None
    usd = amount * p
    name = NAMES.get(symbol, symbol)
    lines = [f"{fmt(amount)} {name} ({symbol.lower()}):"]
    for code in settings["fiat"]:
        rate = fiat_per_usd(code)
        if rate:
            arrow = " ⬅️⬅️⬅️" if highlight and code == highlight else ""
            lines.append(f"{fmt(usd * rate)} {code}{arrow}")
    for code in settings["crypto"]:
        cp = price_usdt(code.upper())
        if cp:
            arrow = " ⬅️⬅️⬅️" if highlight and code == highlight else ""
            lines.append(f"{fmt(usd / cp)} {code}{arrow}")
    return lines


def convert_keyboard(symbol, amount):
    return {
        "inline_keyboard": [
            [{
                "text": NAMES.get(symbol, symbol),
                "url": f"https://www.binance.com/en/trade/{symbol}_USDT",
            }],
            [
                {"text": "Delete", "callback_data": "del"},
                {"text": "▼ Show P2P prices", "callback_data": f"p2p:{symbol}:{amount}"},
            ],
        ]
    }


def rpc(url, method, params):
    d = http_json(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    return d.get("result")


EVM_CHAINS = [
    ("Ethereum", "https://ethereum-rpc.publicnode.com", "ETH"),
    ("BSC", "https://bsc-dataseed.binance.org", "BNB"),
    ("Base", "https://mainnet.base.org", "ETH"),
    ("Ink", "https://rpc-gel.inkonchain.com", "ETH"),
]


def evm_check(addr):
    lines = [f"🔎 <code>{addr}</code>"]
    for name, url, sym in EVM_CHAINS:
        try:
            bal = int(rpc(url, "eth_getBalance", [addr, "latest"]), 16) / 1e18
            lines.append(f"{name}: {fmt(bal)} {sym}")
        except Exception:
            lines.append(f"{name}: -")
    lines.append(f'\n<a href="https://etherscan.io/address/{addr}">Etherscan</a> · '
                 f'<a href="https://bscscan.com/address/{addr}">BscScan</a> · '
                 f'<a href="https://debank.com/profile/{addr}">DeBank</a>')
    return "\n".join(lines)


def sol_check(addr):
    try:
        d = http_json("https://api.mainnet-beta.solana.com",
                      {"jsonrpc": "2.0", "id": 1, "method": "getBalance", "params": [addr]})
        bal = d["result"]["value"] / 1e9
        return (f"🔎 <code>{addr}</code>\nSolana: {fmt(bal)} SOL\n\n"
                f'<a href="https://solscan.io/account/{addr}">Solscan</a>')
    except Exception:
        return None


def gas_text():
    lines = ["⛽ Gas sekarang:"]
    for name, url, sym in EVM_CHAINS:
        try:
            gwei = int(rpc(url, "eth_gasPrice", []), 16) / 1e9
            lines.append(f"{name}: {fmt(gwei)} gwei")
        except Exception:
            lines.append(f"{name}: -")
    return "\n".join(lines)


def chart_photo(chat_id, symbol, reply_to=None, interval="1h", limit=48):
    try:
        klines = http_json(
            f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}USDT&interval={interval}&limit={limit}"
        )
        closes = [float(k[4]) for k in klines]
        labels = [datetime.fromtimestamp(k[0] / 1000, WIB).strftime("%d/%m %H:%M") for k in klines]
    except Exception:
        tg("sendMessage", {"chat_id": chat_id, "text": f"Chart {symbol} tidak ditemukan.",
                           "reply_to_message_id": reply_to})
        return
    change = (closes[-1] / closes[0] - 1) * 100 if closes[0] else 0
    cfg = {
        "type": "line",
        "data": {"labels": labels, "datasets": [{
            "label": f"{symbol}/USDT", "data": closes, "fill": False,
            "borderColor": "#16c784" if change >= 0 else "#ea3943",
            "pointRadius": 0, "borderWidth": 2,
        }]},
        "options": {"title": {"display": True, "text": f"{symbol}/USDT 48 jam"}},
    }
    url = "https://quickchart.io/chart?w=900&h=500&c=" + urllib.parse.quote(json.dumps(cfg))
    arrow = "▲" if change >= 0 else "▼"
    tg("sendPhoto", {
        "chat_id": chat_id, "photo": url, "reply_to_message_id": reply_to,
        "reply_markup": {"inline_keyboard": [[
            {"text": "1H", "callback_data": f"chart:{symbol}:1h:48"},
            {"text": "4H", "callback_data": f"chart:{symbol}:4h:42"},
            {"text": "1D", "callback_data": f"chart:{symbol}:1d:30"},
            {"text": "Delete", "callback_data": "del"},
        ]]},
        "caption": f"{NAMES.get(symbol, symbol)} ({symbol}): {fmt(closes[-1])} USDT "
                   f"({arrow} {fmt(abs(change))}% 48 jam)",
    })


def calc(expr):
    tree = ast.parse(expr.replace("^", "**"), mode="eval")
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = ev(node.operand)
            return v if isinstance(node.op, ast.UAdd) else -v
        if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.Pow, ast.FloorDiv)
        ):
            a, b = ev(node.left), ev(node.right)
            return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b,
                    ast.Div: a / b, ast.Mod: a % b, ast.Pow: a ** b,
                    ast.FloorDiv: a // b}[type(node.op)]
        raise ValueError("bad")
    return ev(tree)


TZMAP = {"WIB": 7, "WITA": 8, "WIT": 9, "UTC": 0, "GMT": 0, "SGT": 8, "JST": 9,
         "CET": 1, "EST": -5, "PST": -8, "MSK": 3, "IST": 5.5}


def tz_convert(hh, mm, tz):
    base = datetime(2026, 1, 1, hh, mm, tzinfo=timezone(timedelta(hours=TZMAP[tz])))
    out = []
    for name in ("WIB", "WITA", "WIT", "UTC", "SGT", "JST", "CET", "EST", "PST"):
        t = base.astimezone(timezone(timedelta(hours=TZMAP[name])))
        out.append(f"{t.strftime('%H:%M')} {name}")
    return f"🕐 {hh:02d}:{mm:02d} {tz} =\n" + "\n".join(out)


def id_estimate(uid):
    table = [(10_000_000, 2013), (50_000_000, 2015), (100_000_000, 2016),
             (200_000_000, 2017), (400_000_000, 2018), (700_000_000, 2019),
             (1_000_000_000, 2020), (1_500_000_000, 2021), (2_000_000_000, 2022),
             (4_000_000_000, 2022), (5_500_000_000, 2023), (7_000_000_000, 2024),
             (8_500_000_000, 2025)]
    for limit, y in table:
        if uid < limit:
            return y
    return 2026


def settings_keyboard(s, page="menu"):
    if page == "menu":
        rows = [
            [{"text": "🏦 Primary Currencies Settings", "callback_data": "set:cur"}],
            [{"text": "🛠 Functionality Settings", "callback_data": "set:func"}],
            [{"text": "🌐 Language Settings", "callback_data": "set:lang"}],
            [{"text": "Delete", "callback_data": "del"}],
        ]
        text = ("⚙️ Settings\n\nDi sini kamu bisa mengubah perilaku bot untuk chat ini saja. "
                "Kalau kamu admin grup, ubah dari dalam grupnya, bukan dari chat pribadi.")
    elif page == "cur":
        rows = [[{"text": "National values", "callback_data": "noop"}]]
        for i in range(0, len(NATIONAL), 4):
            rows.append([
                {"text": ("✅ " if c in s["fiat"] else "❌ ") + c,
                 "callback_data": f"tog:fiat:{c}"}
                for c in NATIONAL[i:i + 4]
            ])
        rows.append([{"text": "Crypto values", "callback_data": "noop"}])
        for i in range(0, len(CRYPTO_OUT), 4):
            rows.append([
                {"text": ("✅ " if c in s["crypto"] else "❌ ") + c,
                 "callback_data": f"tog:crypto:{c}"}
                for c in CRYPTO_OUT[i:i + 4]
            ])
        rows.append([{"text": "Go back", "callback_data": "set:menu"}])
        text = ("🏦 Primary Currencies Settings\n\nPilih mata uang utama untuk menampilkan "
                "harga koin di chat ini.")
    elif page == "func":
        rows = [[
            {"text": ("✅ " if k in s["funcs"] else "❌ ") + label,
             "callback_data": f"tog:func:{k}"}
        ] for k, label in FUNCS]
        rows.append([{"text": "Go back", "callback_data": "set:menu"}])
        text = ("🛠 Functionality Settings\n\nPilih fungsi yang aktif di chat ini. "
                "Berguna kalau bot tidak perlu bereaksi ke setiap alamat EVM/SOL dan sebagainya.")
    else:
        rows = [[
            {"text": ("✅ " if s["lang"] == "en" else "") + "en", "callback_data": "lang:en"},
            {"text": ("✅ " if s["lang"] == "id" else "") + "id", "callback_data": "lang:id"},
        ], [{"text": "Go back", "callback_data": "set:menu"}]]
        text = "🌐 Language Settings"
    return text, {"inline_keyboard": rows}


HELP = (
    "🔄 <b>R Convert Official</b>\n\n"
    "Kirim jumlah + simbol, langsung saya konversikan:\n"
    "<code>0.009934 SOL IDR</code>\n<code>2 ETH</code>\n<code>100000 SHIB</code>\n\n"
    "Perintah:\n"
    "/start — bantuan ini\n"
    "/settings — mata uang, fungsi, bahasa per chat\n"
    "/c btc — chart koin 48 jam\n"
    "/id — ID kamu / reply / @username\n"
    "/gas — gas ETH/BSC/Base/Ink\n\n"
    "Juga bisa: kalkulator <code>2+3*4</code>, tempel alamat EVM/SOL, "
    "<code>18:00 WIB</code>, unix timestamp.\n\n"
    f"🌐 {SITE}"
)


def send(chat_id, text, reply_to=None, markup=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
               "disable_web_page_preview": True}
    if reply_to:
        payload["reply_to_message_id"] = reply_to
    if markup:
        payload["reply_markup"] = markup
    return tg("sendMessage", payload)


def handle_callback(cb):
    data = cb.get("data") or ""
    msg = cb.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    msg_id = msg.get("message_id")
    tg("answerCallbackQuery", {"callback_query_id": cb.get("id")})
    if not chat_id:
        return
    if data == "del":
        tg("deleteMessage", {"chat_id": chat_id, "message_id": msg_id})
        return
    if data == "noop":
        return
    if data.startswith("chart:"):
        _, sym, interval, limit = data.split(":")
        chart_photo(chat_id, sym, None, interval, int(limit))
        return
    s = load_settings(chat_id)
    if data.startswith("set:"):
        text, markup = settings_keyboard(s, data.split(":", 1)[1])
        tg("editMessageText", {"chat_id": chat_id, "message_id": msg_id, "text": text,
                               "reply_markup": markup})
        return
    if data.startswith("tog:"):
        _, kind, code = data.split(":", 2)
        key = {"fiat": "fiat", "crypto": "crypto", "func": "funcs"}[kind]
        if code in s[key]:
            s[key].remove(code)
        else:
            s[key].append(code)
        save_settings(chat_id, s)
        page = "cur" if kind in ("fiat", "crypto") else "func"
        text, markup = settings_keyboard(s, page)
        tg("editMessageText", {"chat_id": chat_id, "message_id": msg_id, "text": text,
                               "reply_markup": markup})
        return
    if data.startswith("lang:"):
        s["lang"] = data.split(":", 1)[1]
        save_settings(chat_id, s)
        text, markup = settings_keyboard(s, "lang")
        tg("editMessageText", {"chat_id": chat_id, "message_id": msg_id, "text": text,
                               "reply_markup": markup})
        return
    if data.startswith("p2p:"):
        _, symbol, amount = data.split(":", 2)
        amount = float(amount)
        p = price_usdt(symbol)
        idr = usdt_idr()
        extra = ""
        if p and idr:
            extra = (f"\n\nP2P/IDR (Indodax USDT/IDR Rp{fmt(idr)}):\n"
                     f"{fmt(amount * p * idr)} idr")
            try:
                for side, label in (("BUY", "Beli USDT"), ("SELL", "Jual USDT")):
                    d = http_json(
                        "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search",
                        {"asset": "USDT", "fiat": "IDR", "tradeType": side,
                         "page": 1, "rows": 1, "payTypes": [], "publisherType": None},
                    )
                    adv = (d.get("data") or [{}])[0].get("adv") or {}
                    price = float(adv.get("price") or 0)
                    if price:
                        extra += f"\nBinance P2P {label}: Rp{fmt(price)}/USDT = {fmt(amount * p * price)} idr"
            except Exception:
                pass
        old = msg.get("text") or ""
        if "P2P/IDR" not in old:
            tg("editMessageText", {
                "chat_id": chat_id, "message_id": msg_id,
                "text": f"<pre>{old}{extra}</pre>", "parse_mode": "HTML",
                "reply_markup": convert_keyboard(symbol, amount),
            })
        return


def handle_message(msg):
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    text = (msg.get("text") or "").strip()
    if not chat_id or not text:
        return
    is_private = chat.get("type") == "private"
    msg_id = msg.get("message_id")
    s = load_settings(chat_id)
    low = text.lower()
    cmd = re.match(r"^/(\w+)(@\w+)?\s*(.*)$", text, re.S)

    if cmd:
        name, arg = cmd.group(1).lower(), cmd.group(3).strip()
        if name in ("start", "help"):
            send(chat_id, HELP, msg_id if not is_private else None)
        elif name == "settings":
            t, markup = settings_keyboard(s)
            send(chat_id, t, msg_id, markup)
        elif name == "c" and "chart" in s["funcs"]:
            sym = (arg.split()[0].upper() if arg else "BTC")
            chart_photo(chat_id, sym, msg_id)
        elif name == "add_rare_currency":
            code = arg.strip().lower()
            if code and code not in s["fiat"]:
                s["fiat"].append(code)
                save_settings(chat_id, s)
            send(chat_id, f"Mata uang {code} ditambahkan ke output chat ini.", msg_id)
        elif name == "p":
            sym = (arg.split()[0].upper() if arg else "BTC")
            try:
                d = http_json(f"https://data-api.binance.vision/api/v3/ticker/24hr?symbol={sym}USDT")
                chg = float(d["priceChangePercent"])
                arrow = "▲" if chg >= 0 else "▼"
                idr = usdt_idr()
                send(chat_id,
                     f"<b>{NAMES.get(sym, sym)} ({sym})</b>\n"
                     f"Harga: {fmt(float(d['lastPrice']))} USDT ({arrow} {fmt(abs(chg))}% 24 jam)\n"
                     + (f"IDR: Rp{fmt(float(d['lastPrice']) * idr)}\n" if idr else "")
                     + f"High 24j: {fmt(float(d['highPrice']))} · Low: {fmt(float(d['lowPrice']))}\n"
                     f"Volume: {fmt(float(d['quoteVolume']))} USDT", msg_id)
            except Exception:
                send(chat_id, f"Token {sym} tidak ditemukan.", msg_id)
        elif name == "gas" and "gas" in s["funcs"]:
            send(chat_id, gas_text(), msg_id)
        elif name == "id":
            reply = msg.get("reply_to_message") or {}
            if arg.startswith("@"):
                got = tg("getChat", {"chat_id": arg})
                if got and got.get("ok"):
                    c = got["result"]
                    send(chat_id, f"ID {arg}: <code>{c['id']}</code>\n"
                                  f"Tipe: {c.get('type')}", msg_id)
                else:
                    send(chat_id, f"{arg} tidak ditemukan / bukan publik.", msg_id)
            elif reply.get("from"):
                u = reply["from"]
                send(chat_id, f"ID {u.get('first_name', '')}: <code>{u['id']}</code>\n"
                              f"Akun dibuat sekitar {id_estimate(u['id'])} (perkiraan)", msg_id)
            else:
                u = msg.get("from") or {}
                send(chat_id, f"ID kamu: <code>{u.get('id')}</code>\n"
                              f"ID chat ini: <code>{chat_id}</code>\n"
                              f"Akun dibuat sekitar {id_estimate(u.get('id', 0))} (perkiraan)",
                     msg_id)
        elif name == "q" and "quote" in s["funcs"]:
            reply = msg.get("reply_to_message") or {}
            if reply.get("text"):
                who = (reply.get("from") or {}).get("first_name", "")
                send(chat_id, f"💬 <i>“{reply['text']}”</i>\n— {who}", msg_id)
        return

    if "evm" in s["funcs"] and re.fullmatch(r"0x[0-9a-fA-F]{40}", text):
        send(chat_id, evm_check(text), msg_id)
        return
    if "soladdr" in s["funcs"] and re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", text) \
            and not text.isalpha():
        got = sol_check(text)
        if got:
            send(chat_id, got, msg_id)
            return
    if "unix" in s["funcs"] and re.fullmatch(r"\d{10}(\d{3})?", text):
        ts = int(text[:10])
        dt_wib = datetime.fromtimestamp(ts, WIB)
        dt_utc = datetime.fromtimestamp(ts, timezone.utc)
        send(chat_id, f"⏱ <code>{text}</code>\n"
                      f"WIB: {dt_wib.strftime('%d %b %Y %H:%M:%S')}\n"
                      f"UTC: {dt_utc.strftime('%d %b %Y %H:%M:%S')}", msg_id)
        return
    m = re.fullmatch(r"(\d{1,2})[:.](\d{2})\s*([A-Za-z]{3,4})", text)
    if m and "tz" in s["funcs"] and m.group(3).upper() in TZMAP:
        send(chat_id, tz_convert(int(m.group(1)), int(m.group(2)),
                                 m.group(3).upper()), msg_id)
        return
    if low in ("gas", "gwei") and "gas" in s["funcs"]:
        send(chat_id, gas_text(), msg_id)
        return
    m = re.fullmatch(r"([\d][\d.,]*)\s*(k|rb|ribu|jt|juta|m)?\s*([A-Za-z]{2,15})(?:\s+(?:to|ke)\s+([A-Za-z]{2,15})|\s+([A-Za-z]{2,15}))?", text, re.I)
    amount = symbol = highlight = None
    if m:
        try:
            amount = float(m.group(1).replace(",", "."))
            mult = {"k": 1e3, "rb": 1e3, "ribu": 1e3, "jt": 1e6, "juta": 1e6, "m": 1e6}
            amount *= mult.get((m.group(2) or "").lower(), 1)
            symbol = m.group(3).upper()
            highlight = (m.group(4) or m.group(5) or "").lower() or None
        except ValueError:
            amount = None
    if amount is None:
        m2 = re.fullmatch(r"([A-Za-z]{2,15})\s+([\d][\d.,]*)", text)
        if m2:
            symbol = m2.group(1).upper()
            amount = float(m2.group(2).replace(",", "."))
    if amount is not None and symbol and symbol not in TZMAP:
        lines = convert_lines(amount, symbol, s, highlight)
        if lines:
            send(chat_id, "<pre>" + "\n".join(lines) + "</pre>\n<i>Real-time price from Binance · automatically updated</i>", msg_id,
                 convert_keyboard(symbol, amount))
            return
        if is_private:
            send(chat_id, f"Token {symbol} tidak ditemukan. Contoh: <code>0.5 BTC</code>",
                 msg_id)
            return
    if "calculator" in s["funcs"]:
        expr = text[1:].strip() if text.startswith("=") else text
        if re.fullmatch(r"[\d\s\.\+\-\*/%\(\)\^]+", expr) and re.search(r"[\+\-\*/%\^]", expr):
            try:
                send(chat_id, f"🧮 <code>{expr} = {fmt(calc(expr))}</code>", msg_id)
                return
            except Exception:
                pass
    if is_private:
        send(chat_id, HELP)


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"R Convert Official bot webhook OK")

    def do_POST(self):
        if WEBHOOK_SECRET and \
                self.headers.get("X-Telegram-Bot-Api-Secret-Token", "") != WEBHOOK_SECRET:
            self.send_response(401)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            update = json.loads(raw.decode())
            if update.get("inline_query"):
                iq = update["inline_query"]
                q = (iq.get("query") or "").strip()
                results = []
                m = re.fullmatch(r"([\d][\d.,]*)\s*([A-Za-z]{2,15})(?:\s+([A-Za-z]{2,15}))?", q)
                if m:
                    amt = float(m.group(1).replace(",", "."))
                    sym = m.group(2).upper()
                    lines = convert_lines(amt, sym, load_settings(iq["from"]["id"]))
                    if lines:
                        results.append({
                            "type": "article", "id": "1",
                            "title": f"{fmt(amt)} {sym} = {lines[1] if len(lines) > 1 else ''}",
                            "description": " · ".join(lines[1:4]),
                            "input_message_content": {
                                "message_text": "<pre>" + "\n".join(lines) + "</pre>",
                                "parse_mode": "HTML",
                            },
                            "reply_markup": convert_keyboard(sym, amt),
                        })
                tg("answerInlineQuery", {"inline_query_id": iq["id"], "results": results,
                                         "cache_time": 10})
            elif update.get("callback_query"):
                handle_callback(update["callback_query"])
            elif update.get("message"):
                handle_message(update["message"])
        except Exception:
            pass
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def log_message(self, *args):
        pass
