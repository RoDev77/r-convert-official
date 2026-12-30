"""Kurs USDT/IDR live dari Indodax untuk situs R Convert. Balas {"rate": ...}"""
import json
import urllib.request
from http.server import BaseHTTPRequestHandler


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            req = urllib.request.Request(
                "https://indodax.com/api/ticker/usdtidr",
                headers={"User-Agent": "RConvert/1.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read().decode())
            body = json.dumps({"rate": float(data["ticker"]["last"])}).encode()
            code = 200
        except Exception as e:
            body = json.dumps({"error": str(e)}).encode()
            code = 502
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "public, s-maxage=20, stale-while-revalidate=60")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass
