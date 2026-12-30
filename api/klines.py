"""Proxy Binance klines untuk sparkline situs R Convert.
GET /api/klines?symbol=BTCUSDT -> array klines 1 jam x 24."""
import json
import re
import urllib.request
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        symbol = (q.get("symbol") or ["BTCUSDT"])[0].upper()
        if not re.fullmatch(r"[A-Z0-9]{5,20}", symbol):
            symbol = "BTCUSDT"
        try:
            req = urllib.request.Request(
                f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}&interval=1h&limit=24",
                headers={"User-Agent": "RConvert/1.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                body = r.read()
            code = 200
        except Exception as e:
            body = json.dumps({"error": str(e)}).encode()
            code = 502
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "public, s-maxage=60, stale-while-revalidate=120")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass
