"""One-time webhook setup. Visit /api/setup?key=<TELEGRAM_WEBHOOK_SECRET>
after env vars are set in Vercel. Uses the token from env, so the token
never appears in a URL or chat."""
import json
import os
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        key = (q.get("key") or [""])[0]
        if not WEBHOOK_SECRET or key != WEBHOOK_SECRET:
            self._send(401, "unauthorized")
            return
        if not BOT_TOKEN:
            self._send(500, "TELEGRAM_BOT_TOKEN belum diisi di Vercel env")
            return
        host = self.headers.get("Host", "")
        webhook_url = f"https://{host}/api/webhook"
        payload = json.dumps(
            {
                "url": webhook_url,
                "secret_token": WEBHOOK_SECRET,
                "allowed_updates": ["message", "callback_query", "inline_query"],
                "drop_pending_updates": True,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{BOT_TOKEN}/setWebhook",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                result = json.loads(r.read().decode("utf-8"))
        except Exception as e:
            self._send(502, f"setWebhook gagal: {e}")
            return
        for method, payload in (
            ("setMyDescription", {"description": "R Convert Official crypto converter bot. Send 0.009934 SOL IDR in a group or private chat and get instant conversions in usd/idr/eth/btc/bnb/sol. /settings for per-chat currencies, /c btc for charts, /id, /gas. Web: rconvertofficial.my.id"}),
            ("setMyShortDescription", {"short_description": "Instant crypto conversion: 0.5 BTC, 100000 SHIB, 100000 IDR"}),
        ):
            try:
                reqx = urllib.request.Request(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/{method}",
                    data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json"},
                )
                urllib.request.urlopen(reqx, timeout=10).read()
            except Exception:
                pass
        # set bot commands too (best effort)
        cmds = json.dumps(
            {
                "commands": [
                    {"command": "start", "description": "Start / how to use"},
                    {"command": "settings", "description": "output currencies, language and triggers settings"},
                    {"command": "c", "description": "chart of coin (/c btc)"},
                    {"command": "id", "description": "show id and creation date (/id @username)"},
                    {"command": "gas", "description": "gas ETH/BSC/Base/Ink"},
                    {"command": "p", "description": "coin price (/p btc)"},
                    {"command": "help", "description": "Help"},
                ]
            }
        ).encode("utf-8")
        try:
            req2 = urllib.request.Request(
                f"https://api.telegram.org/bot{BOT_TOKEN}/setMyCommands",
                data=cmds,
                headers={"Content-Type": "application/json"},
            )
            urllib.request.urlopen(req2, timeout=10).read()
        except Exception:
            pass
        self._send(200, f"Webhook terpasang ke {webhook_url}: {result.get('description', 'ok')}")

    def _send(self, code, text):
        body = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass
