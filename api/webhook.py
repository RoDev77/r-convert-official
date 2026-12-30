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

NAMES = {"KITA": "SwapKita V3",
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
LANGS = [("en", "🇬🇧 English"), ("id", "🇮🇩 Indonesia"), ("es", "🇪🇸 Español"),
         ("ru", "🇷🇺 Русский"), ("zh", "🇨🇳 中文"), ("ja", "🇯🇵 日本語")]
STR = {
 "en": {"settings": "⚙️ Settings\n\nHere you can change the bot behavior for this chat only. If you are a group admin, change it inside the group, not from a private chat.",
        "cur": "🏦 Primary Currencies Settings\n\nChoose the main currencies to display coin prices in this chat.",
        "func": "🛠 Functionality Settings\n\nChoose which functions are active in this chat. Useful if the bot does not need to react to every EVM/SOL address and so on.",
        "lang": "🌐 Language Settings\n\nChoose the bot language for this chat.",
        "notfound": "Token {x} not found.", "notfound_ex": "Token {x} not found. Example: <code>0.5 BTC</code>",
        "chart404": "Chart {x} not found.", "added": "Currency {x} added to this chat output.",
        "price": "Price", "high": "24h High", "low": "24h Low", "vol": "Volume", "hours": "24h",
        "created": "Account created around {x} (estimate)", "pub404": "{x} not found / not public.",
        "buy": "Buy USDT", "sell": "Sell USDT",
        "help1": "Send an amount + symbol and I will convert it instantly:",
        "commands": "Commands:", "start": "this help", "settings_c": "currencies, functions, language per chat",
        "chart_c": "48-hour coin chart", "id_c": "your ID / reply / @username",
        "also": "Also works: calculator <code>2+3*4</code>, paste an EVM/SOL address, <code>18:00 WIB</code>, unix timestamp."},
 "id": {"settings": "⚙️ Pengaturan\n\nDi sini kamu bisa mengubah perilaku bot untuk chat ini saja. Kalau kamu admin grup, ubah dari dalam grupnya, bukan dari chat pribadi.",
        "cur": "🏦 Pengaturan Mata Uang Utama\n\nPilih mata uang utama untuk menampilkan harga koin di chat ini.",
        "func": "🛠 Pengaturan Fungsi\n\nPilih fungsi yang aktif di chat ini. Berguna kalau bot tidak perlu bereaksi ke setiap alamat EVM/SOL dan sebagainya.",
        "lang": "🌐 Pengaturan Bahasa\n\nPilih bahasa bot untuk chat ini.",
        "notfound": "Token {x} tidak ditemukan.", "notfound_ex": "Token {x} tidak ditemukan. Contoh: <code>0.5 BTC</code>",
        "chart404": "Chart {x} tidak ditemukan.", "added": "Mata uang {x} ditambahkan ke output chat ini.",
        "price": "Harga", "high": "High 24j", "low": "Low 24j", "vol": "Volume", "hours": "24 jam",
        "created": "Akun dibuat sekitar {x} (perkiraan)", "pub404": "{x} tidak ditemukan / bukan publik.",
        "buy": "Beli USDT", "sell": "Jual USDT",
        "help1": "Kirim jumlah + simbol, langsung saya konversikan:",
        "commands": "Perintah:", "start": "bantuan ini", "settings_c": "mata uang, fungsi, bahasa per chat",
        "chart_c": "chart koin 48 jam", "id_c": "ID kamu / reply / @username",
        "also": "Juga bisa: kalkulator <code>2+3*4</code>, tempel alamat EVM/SOL, <code>18:00 WIB</code>, unix timestamp."},
 "es": {"settings": "⚙️ Ajustes\n\nAquí puedes cambiar el comportamiento del bot solo para este chat.",
        "cur": "🏦 Monedas principales\n\nElige las monedas para mostrar precios en este chat.",
        "func": "🛠 Funciones\n\nElige qué funciones están activas en este chat.",
        "lang": "🌐 Idioma\n\nElige el idioma del bot para este chat.",
        "notfound": "Token {x} no encontrado.", "notfound_ex": "Token {x} no encontrado. Ejemplo: <code>0.5 BTC</code>",
        "chart404": "Gráfico {x} no encontrado.", "added": "Moneda {x} añadida a este chat.",
        "price": "Precio", "high": "Máx 24h", "low": "Mín 24h", "vol": "Volumen", "hours": "24h",
        "created": "Cuenta creada hacia {x} (estimación)", "pub404": "{x} no encontrado / no público.",
        "buy": "Comprar USDT", "sell": "Vender USDT",
        "help1": "Envía una cantidad + símbolo y lo convierto al instante:",
        "commands": "Comandos:", "start": "esta ayuda", "settings_c": "monedas, funciones, idioma por chat",
        "chart_c": "gráfico de 48 horas", "id_c": "tu ID / respuesta / @usuario",
        "also": "También: calculadora <code>2+3*4</code>, direcciones EVM/SOL, <code>18:00 WIB</code>, timestamp unix."},
 "ru": {"settings": "⚙️ Настройки\n\nЗдесь можно изменить поведение бота только для этого чата.",
        "cur": "🏦 Основные валюты\n\nВыберите валюты для отображения цен в этом чате.",
        "func": "🛠 Функции\n\nВыберите активные функции в этом чате.",
        "lang": "🌐 Язык\n\nВыберите язык бота для этого чата.",
        "notfound": "Токен {x} не найден.", "notfound_ex": "Токен {x} не найден. Пример: <code>0.5 BTC</code>",
        "chart404": "График {x} не найден.", "added": "Валюта {x} добавлена в этот чат.",
        "price": "Цена", "high": "Макс 24ч", "low": "Мин 24ч", "vol": "Объём", "hours": "24ч",
        "created": "Аккаунт создан около {x} (оценка)", "pub404": "{x} не найден / не публичный.",
        "buy": "Купить USDT", "sell": "Продать USDT",
        "help1": "Отправьте сумму + символ, и я мгновенно конвертирую:",
        "commands": "Команды:", "start": "эта справка", "settings_c": "валюты, функции, язык чата",
        "chart_c": "график за 48 часов", "id_c": "ваш ID / ответ / @username",
        "also": "Также: калькулятор <code>2+3*4</code>, адреса EVM/SOL, <code>18:00 WIB</code>, unix timestamp."},
 "zh": {"settings": "⚙️ 设置\n\n在这里可以更改此聊天中机器人的行为。",
        "cur": "🏦 主要货币\n\n选择在此聊天中显示价格的货币。",
        "func": "🛠 功能设置\n\n选择在此聊天中启用的功能。",
        "lang": "🌐 语言设置\n\n选择此聊天的机器人语言。",
        "notfound": "未找到代币 {x}。", "notfound_ex": "未找到代币 {x}。示例：<code>0.5 BTC</code>",
        "chart404": "未找到 {x} 图表。", "added": "货币 {x} 已添加到此聊天。",
        "price": "价格", "high": "24h 最高", "low": "24h 最低", "vol": "成交量", "hours": "24h",
        "created": "账户创建于 {x} 年左右（估计）", "pub404": "{x} 未找到 / 非公开。",
        "buy": "买入 USDT", "sell": "卖出 USDT",
        "help1": "发送数量 + 符号，我会立即转换：",
        "commands": "命令：", "start": "此帮助", "settings_c": "每个聊天的货币、功能、语言",
        "chart_c": "48 小时图表", "id_c": "你的 ID / 回复 / @用户名",
        "also": "还支持：计算器 <code>2+3*4</code>、EVM/SOL 地址、<code>18:00 WIB</code>、unix 时间戳。"},
 "ja": {"settings": "⚙️ 設定\n\nこのチャットでのボットの動作を変更できます。",
        "cur": "🏦 主要通貨\n\nこのチャットで価格を表示する通貨を選んでください。",
        "func": "🛠 機能設定\n\nこのチャットで有効にする機能を選んでください。",
        "lang": "🌐 言語設定\n\nこのチャットのボット言語を選んでください。",
        "notfound": "トークン {x} が見つかりません。", "notfound_ex": "トークン {x} が見つかりません。例：<code>0.5 BTC</code>",
        "chart404": "{x} のチャートが見つかりません。", "added": "通貨 {x} をこのチャットに追加しました。",
        "price": "価格", "high": "24h 高値", "low": "24h 安値", "vol": "出来高", "hours": "24h",
        "created": "アカウント作成は {x} 年頃（推定）", "pub404": "{x} が見つかりません / 非公開です。",
        "buy": "USDT 購入", "sell": "USDT 売却",
        "help1": "数量 + シンボルを送るとすぐに変換します：",
        "commands": "コマンド：", "start": "このヘルプ", "settings_c": "チャットごとの通貨・機能・言語",
        "chart_c": "48時間チャート", "id_c": "あなたの ID / 返信 / @username",
        "also": "その他：電卓 <code>2+3*4</code>、EVM/SOL アドレス、<code>18:00 WIB</code>、unix タイムスタンプ。"},
}
def T(s, key, **kw):
    txt = STR.get(s.get("lang", "en"), STR["en"]).get(key) or STR["en"][key]
    return txt.format(**kw) if kw else txt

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
    "lang": "en",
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
    s = firestore_load(chat_id)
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
    firestore_save(chat_id, s)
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


def _firestore_doc(chat_id):
    raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
    if not raw:
        return None, None
    try:
        info = json.loads(raw)
        from google.oauth2 import service_account
        import google.auth.transport.requests
        creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/datastore"])
        creds.refresh(google.auth.transport.requests.Request())
        base = (f"https://firestore.googleapis.com/v1/projects/{info['project_id']}"
                f"/databases/(default)/documents/rconvert_settings/{chat_id}")
        return base, {"Authorization": f"Bearer {creds.token}"}
    except Exception:
        return None, None


def firestore_load(chat_id):
    base, headers = _firestore_doc(chat_id)
    if not base:
        return None
    try:
        d = http_json(base, headers=headers)
        return json.loads(d["fields"]["data"]["stringValue"])
    except Exception:
        return None


def firestore_save(chat_id, s):
    base, headers = _firestore_doc(chat_id)
    if not base:
        return
    try:
        req = urllib.request.Request(
            base + "?updateMask.fieldPaths=data",
            data=json.dumps({"fields": {"data": {"stringValue": json.dumps(s)}}}).encode(),
            method="PATCH",
            headers={**headers, "Content-Type": "application/json"},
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
        if symbol == "KITA":
            g = http_json(
                "https://launch.gamatiles.com/api/tokens/"
                "0x11e9285d25d0a379df2ea44dce9804abd8a03333"
            )
            eth = http_json(
                "https://data-api.binance.vision/api/v3/ticker/price?symbol=ETHUSDT"
            )
            p = float(g["price"]) * float(eth["price"])
        else:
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
                "url": ("https://launch.gamatiles.com/tile/0x11e9285d25d0a379df2ea44dce9804abd8a03333"
                        if symbol == "KITA" else f"https://www.binance.com/en/trade/{symbol}_USDT"),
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


def gas_text(s=None):
    lines = ["⛽ Gas sekarang:" if s and s.get("lang") == "id" else "⛽ Current gas:"]
    for name, url, sym in EVM_CHAINS:
        try:
            gwei = int(rpc(url, "eth_gasPrice", []), 16) / 1e9
            lines.append(f"{name}: {fmt(gwei)} gwei")
        except Exception:
            lines.append(f"{name}: -")
    return "\n".join(lines)


def chart_photo(chat_id, symbol, reply_to=None, interval="1h", limit=48, s=None):
    try:
        if symbol == "KITA":
            candles = http_json(
                "https://launch.gamatiles.com/api/tokens/"
                "0x11e9285d25d0a379df2ea44dce9804abd8a03333/candles"
            )
            eth = price_usdt("ETH") or 0
            step = max(1, len(candles) // 60)
            picked = candles[::step]
            closes = [float(k["close"]) * eth for k in picked]
            labels = [datetime.fromtimestamp(k["time"], WIB).strftime("%d/%m %H:%M") for k in picked]
            interval = "All Time"
        else:
            klines = http_json(
                f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}USDT&interval={interval}&limit={limit}"
            )
            closes = [float(k[4]) for k in klines]
            labels = [datetime.fromtimestamp(k[0] / 1000, WIB).strftime("%d/%m %H:%M") for k in klines]
    except Exception:
        tg("sendMessage", {"chat_id": chat_id, "text": T(s or {}, "chart404", x=symbol),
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
        "options": {
            "title": {"display": True, "text": f"{symbol}/USDT"},
            "scales": {"yAxes": [{
                "ticks": {
                    "suggestedMin": min(closes) - (max(closes) - min(closes) or max(closes) * 0.01) * 0.15,
                    "suggestedMax": max(closes) + (max(closes) - min(closes) or max(closes) * 0.01) * 0.15,
                }
            }]},
        },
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
                   f"({arrow} {fmt(abs(change))}% · {interval})",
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
            [{"text": T(s, "cur").split("\n")[0], "callback_data": "set:cur"}],
            [{"text": T(s, "func").split("\n")[0], "callback_data": "set:func"}],
            [{"text": T(s, "lang").split("\n")[0], "callback_data": "set:lang"}],
            [{"text": "Delete", "callback_data": "del"}],
        ]
        text = T(s, "settings")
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
        text = T(s, "cur")
    elif page == "func":
        rows = [[
            {"text": ("✅ " if k in s["funcs"] else "❌ ") + label,
             "callback_data": f"tog:func:{k}"}
        ] for k, label in FUNCS]
        rows.append([{"text": "Go back", "callback_data": "set:menu"}])
        text = T(s, "func")
    else:
        rows = []
        for i in range(0, len(LANGS), 2):
            rows.append([
                {"text": ("✅ " if s["lang"] == code else "") + label,
                 "callback_data": f"lang:{code}"}
                for code, label in LANGS[i:i + 2]
            ])
        rows.append([{"text": "Go back", "callback_data": "set:menu"}])
        text = T(s, "lang")
    return text, {"inline_keyboard": rows}


HELP_I18N = {
    "en": ("Welcome. This bot converts crypto instantly in private chats and groups, "
           "with live prices from Binance and IDR rates from Indodax.",
           "How to use", "send an amount and a symbol:", "Features",
           ["Conversion to USD, IDR, ETH, BTC, BNB, SOL and more",
            "Binance P2P and Indodax prices",
            "Coin charts, 24-hour stats, gas tracker",
            "Calculator, EVM/SOL address checker, time zone converter",
            "Per-chat currency, function, and language settings"]),
    "id": ("Selamat datang. Bot ini mengonversi kripto secara instan di chat pribadi maupun grup, "
           "dengan harga live dari Binance dan kurs IDR dari Indodax.",
           "Cara pakai", "kirim jumlah dan simbol:", "Fitur",
           ["Konversi USD, IDR, ETH, BTC, BNB, SOL dan lainnya",
            "Harga P2P Binance dan Indodax",
            "Chart koin, harga 24 jam, gas tracker",
            "Kalkulator, cek alamat EVM/SOL, konversi zona waktu",
            "Pengaturan mata uang, fungsi, dan bahasa per chat"]),
    "es": ("Bienvenido. Este bot convierte cripto al instante en chats privados y grupos, "
           "con precios en vivo de Binance y tasas IDR de Indodax.",
           "Cómo usar", "envía una cantidad y un símbolo:", "Funciones",
           ["Conversión a USD, IDR, ETH, BTC, BNB, SOL y más",
            "Precios P2P de Binance e Indodax",
            "Gráficos, estadísticas de 24 horas, rastreador de gas",
            "Calculadora, verificador de direcciones EVM/SOL, zonas horarias",
            "Monedas, funciones e idioma por chat"]),
    "ru": ("Добро пожаловать. Этот бот мгновенно конвертирует криптовалюту в личных чатах и группах "
           "по живым ценам Binance и курсу IDR Indodax.",
           "Как пользоваться", "отправьте сумму и символ:", "Возможности",
           ["Конвертация в USD, IDR, ETH, BTC, BNB, SOL и другие",
            "Цены Binance P2P и Indodax",
            "Графики, статистика за 24 часа, трекер газа",
            "Калькулятор, проверка адресов EVM/SOL, часовые пояса",
            "Валюты, функции и язык для каждого чата"]),
    "zh": ("欢迎使用。本机器人可在私聊和群组中即时转换加密货币，"
           "价格实时来自 Binance，IDR 汇率来自 Indodax。",
           "使用方法", "发送数量和符号：", "功能",
           ["转换为 USD、IDR、ETH、BTC、BNB、SOL 等",
            "Binance P2P 和 Indodax 价格",
            "币种图表、24 小时统计、Gas 追踪",
            "计算器、EVM/SOL 地址查询、时区转换",
            "每个聊天的货币、功能和语言设置"]),
    "ja": ("ようこそ。このボットはプライベートチャットやグループで暗号資産を即座に変換します。"
           "価格は Binance のリアルタイム、IDR レートは Indodax から取得します。",
           "使い方", "数量とシンボルを送信してください：", "機能",
           ["USD、IDR、ETH、BTC、BNB、SOL などへ変換",
            "Binance P2P と Indodax の価格",
            "コインチャート、24時間統計、ガス追跡",
            "電卓、EVM/SOL アドレス確認、タイムゾーン変換",
            "チャットごとの通貨・機能・言語設定"]),
}


def help_text(s):
    welcome, how, how2, feats, items = HELP_I18N.get(s.get("lang", "en"), HELP_I18N["en"])
    return (
        "🔄 <b>R Convert Official</b>\n"
        "<i>Real-time price from Binance · automatically updated</i>\n\n"
        + welcome + "\n\n"
        f"<b>{how}</b> — {how2}\n"
        "<code>0.009934 SOL IDR</code>\n"
        "<code>0.01 BNB TO IDR</code>\n"
        "<code>100000 SHIB</code>\n\n"
        f"<b>{feats}</b>\n"
        + "\n".join("• " + i for i in items) + "\n\n"
        f"🌐 Website: {SITE}\n"
        "🤖 Bot: @rconvertofficialbot"
    )


def send(chat_id, text, reply_to=None, markup=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
               "disable_web_page_preview": True}
    if reply_to:
        payload["reply_to_message_id"] = reply_to
    if markup:
        payload["reply_markup"] = markup
    return tg("sendMessage", payload)



def top_text():
    try:
        data = http_json("https://data-api.binance.vision/api/v3/ticker/24hr")
        rows = []
        for d in data:
            sym = d["symbol"]
            if not sym.endswith("USDT") or any(x in sym for x in ("UPUSDT", "DOWNUSDT", "BULL", "BEAR")):
                continue
            if float(d["quoteVolume"]) < 1000000:
                continue
            rows.append((sym[:-4], float(d["priceChangePercent"]), float(d["lastPrice"])))
        rows.sort(key=lambda r: r[1], reverse=True)
        lines = ["📈 <b>Top Gainers 24h</b>"]
        lines += [f"{i}. {s}: ▲ {fmt(c)}% ({fmt(p)} USDT)" for i, (s, c, p) in enumerate(rows[:10], 1)]
        lines.append("\n📉 <b>Top Losers 24h</b>")
        lines += [f"{i}. {s}: ▼ {fmt(abs(c))}% ({fmt(p)} USDT)" for i, (s, c, p) in enumerate(rows[-10:][::-1], 1)]
        return "\n".join(lines)
    except Exception:
        return None


def fng_text():
    try:
        d = http_json("https://api.alternative.me/fng/")
        item = d["data"][0]
        v = int(item["value"])
        bar = "█" * (v // 10) + "░" * (10 - v // 10)
        return (f"<b>Fear & Greed Index</b>\n"
                f"<b>{v}/100</b> — {item['value_classification']}\n<code>{bar}</code>")
    except Exception:
        return None


def info_text(sym):
    if sym == "KITA":
        p = price_usdt("KITA")
        return ("<b>SwapKita V3 (KITA)</b>\nTestnet Token on GAMA (GIWA Sepolia)\n"
                f"Price: {fmt(p)} USDT\nSupply: 1,000,000,000 KITA\n"
                "Tile: https://launch.gamatiles.com/tile/0x11e9285d25d0a379df2ea44dce9804abd8a03333")
    try:
        found = http_json("https://api.coingecko.com/api/v3/search?query=" + urllib.parse.quote(sym))
        coins = [c for c in found.get("coins", []) if c["symbol"].upper() == sym]
        if not coins:
            return None
        coin_id = coins[0]["id"]
        d = http_json(
            f"https://api.coingecko.com/api/v3/coins/{coin_id}"
            "?localization=false&tickers=false&community_data=false&developer_data=false")
        md = d["market_data"]
        def money(x):
            return f"${x:,.0f}" if x else "-"
        return (f"<b>{d['name']} ({sym})</b>\n"
                f"Rank: #{d.get('market_cap_rank') or '-'}\n"
                f"Price: {fmt(md['current_price']['usd'])} USDT\n"
                f"Market Cap: {money(md['market_cap']['usd'])}\n"
                f"Circulating Supply: {md['circulating_supply']:,.0f} {sym}\n"
                f"Total Supply: {(md.get('total_supply') or 0):,.0f} {sym}\n"
                f"All-Time High: {fmt(md['ath']['usd'])} USDT")
    except Exception:
        return None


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
        chart_photo(chat_id, sym, None, interval, int(limit), load_settings(chat_id))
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
                for side, label in (("BUY", T(s, "buy")), ("SELL", T(s, "sell"))):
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
            send(chat_id, help_text(s), msg_id if not is_private else None)
        elif name == "settings":
            t, markup = settings_keyboard(s)
            send(chat_id, t, msg_id, markup)
        elif name == "c" and "chart" in s["funcs"]:
            sym = (arg.split()[0].upper() if arg else "BTC")
            chart_photo(chat_id, sym, msg_id, s=s)
        elif name == "add_rare_currency":
            code = arg.strip().lower()
            if code and code not in s["fiat"]:
                s["fiat"].append(code)
                save_settings(chat_id, s)
            send(chat_id, T(s, "added", x=code), msg_id)
        elif name == "p":
            sym = (arg.split()[0].upper() if arg else "BTC")
            try:
                d = http_json(f"https://data-api.binance.vision/api/v3/ticker/24hr?symbol={sym}USDT")
                chg = float(d["priceChangePercent"])
                arrow = "▲" if chg >= 0 else "▼"
                idr = usdt_idr()
                send(chat_id,
                     f"<b>{NAMES.get(sym, sym)} ({sym})</b>\n"
                     f"{T(s, 'price')}: {fmt(float(d['lastPrice']))} USDT ({arrow} {fmt(abs(chg))}% {T(s, 'hours')})\n"
                     + (f"IDR: Rp{fmt(float(d['lastPrice']) * idr)}\n" if idr else "")
                     + f"{T(s, 'high')}: {fmt(float(d['highPrice']))} · {T(s, 'low')}: {fmt(float(d['lowPrice']))}\n"
                     f"{T(s, 'vol')}: {fmt(float(d['quoteVolume']))} USDT", msg_id)
            except Exception:
                send(chat_id, T(s, "notfound", x=sym), msg_id)
        elif name == "top":
            got = top_text()
            send(chat_id, got or T(s, "notfound", x="top"), msg_id)
        elif name in ("fng", "feargreed", "fear"):
            got = fng_text()
            send(chat_id, got or T(s, "notfound", x="fng"), msg_id)
        elif name == "info":
            sym = (arg.split()[0].upper() if arg else "BTC")
            got = info_text(sym)
            send(chat_id, got or T(s, "notfound", x=sym), msg_id)
        elif name == "gas" and "gas" in s["funcs"]:
            send(chat_id, gas_text(s), msg_id)
        elif name == "id":
            reply = msg.get("reply_to_message") or {}
            if arg.startswith("@"):
                got = tg("getChat", {"chat_id": arg})
                if got and got.get("ok"):
                    c = got["result"]
                    send(chat_id, f"ID {arg}: <code>{c['id']}</code>\n"
                                  f"Type: {c.get('type')}", msg_id)
                else:
                    send(chat_id, T(s, "pub404", x=arg), msg_id)
            elif reply.get("from"):
                u = reply["from"]
                send(chat_id, f"ID {u.get('first_name', '')}: <code>{u['id']}</code>\n"
                              + T(s, "created", x=id_estimate(u['id'])), msg_id)
            else:
                u = msg.get("from") or {}
                send(chat_id, f"Your ID: <code>{u.get('id')}</code>\n"
                              f"This chat ID: <code>{chat_id}</code>\n"
                              + T(s, "created", x=id_estimate(u.get('id', 0))),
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
        send(chat_id, gas_text(s), msg_id)
        return
    m = re.fullmatch(r"([\d][\d.,]*)\s*(k|rb|ribu|jt|juta|m)?\s*([A-Za-z]{2,15})(?:\s+(?:to|ke)\s+([A-Za-z]{2,15})|\s+([A-Za-z]{2,15}))?", text, re.I)
    amount = symbol = highlight = None
    if m:
        try:
            amount = float(m.group(1).replace(",", "."))
            mult = {"k": 1e3, "rb": 1e3, "ribu": 1e3, "jt": 1e6, "juta": 1e6, "m": 1e6}
            amount *= mult.get((m.group(2) or "").lower(), 1)
            symbol = m.group(3).upper()
            if symbol == "ITA" and (m.group(2) or "").lower() == "k":
                symbol = "KITA"
                amount /= 1e3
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
            send(chat_id, T(s, "notfound_ex", x=symbol),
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
        send(chat_id, help_text(s))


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
