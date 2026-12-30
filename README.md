# R Convert Crypto

Situs konversi token ke USDT, IDR, dan EUR: https://rconvertofficial.my.id

Bot Telegram: @rconvertofficialbot — kirim `0.5 BTC` atau `100000 SHIB`,
bot membalas konversi dengan harga live Binance + kurs Indodax.

## Struktur
- `index.html` — situs
- `api/webhook.py` — webhook bot Telegram
- `api/setup.py` — pasang webhook sekali jalan: `/api/setup?key=<TELEGRAM_WEBHOOK_SECRET>`

## Environment Variables (Vercel)
- `TELEGRAM_BOT_TOKEN` — token dari @BotFather
- `TELEGRAM_WEBHOOK_SECRET` — string acak untuk verifikasi webhook
