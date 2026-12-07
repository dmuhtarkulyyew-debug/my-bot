import os, threading, time
import telebot
import yfinance as yf
import pandas as pd
from http.server import BaseHTTPRequestHandler, HTTPServer

TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

SYMBOLS = {
    "BTC": "BTC-USD",
"NASDAQ": "NQ=F",
    "EUR/USD": "EURUSD=X",
    "SILVER": "SI=F",
    "GOLD": "GC=F",
}

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def get_signal(name, ticker):
    try:
        df = yf.download(ticker, period="5d", interval="1h", progress=False)
        if df.empty or len(df) < 60:
            return f"{name}: нет данных"
close = df['Close']
if isinstance(close, pd.DataFrame):
    close = close.iloc[:, 0]
close = close.values.flatten()
        r = rsi(close).iloc[-1]
        ema50 = close.ewm(span=50).mean().iloc[-1]
        price = float(close.iloc[-1])
        if r < 30 and price > ema50:
            sig, emoji = "LONG 🟢", "🟢"
            sl, tp = price*0.99, price*1.02
        elif r > 70 and price < ema50:
            sig, emoji = "SHORT 🔴", "🔴"
            sl, tp = price*1.01, price*0.98
        elif price > ema50:
            sig, emoji = "LONG (слабый) 🟡", "🟡"
            sl, tp = price*0.99, price*1.015
        else:
            sig, emoji = "ЖДЁМ ⚪", "⚪"
            sl, tp = price*0.99, price*1.01
        return f"{emoji} {name}: {sig}\nЦена: {price:.2f} | RSI: {r:.1f}\nВход: ~{price:.2f} | SL: {sl:.2f} | TP: {tp:.2f}"
    except Exception as e:
        return f"{name}: ошибка {e}"

def all_signals():
    return "📊 СИГНАЛЫ (1H):\n\n" + "\n\n".join([get_signal(n, t) for n, t in SYMBOLS.items()])

@bot.message_handler(commands=['start'])
def start(m):
    bot.reply_to(m, "Привет! Бот сигналов работает 🔥\nНапиши /signal чтобы получить сигналы по BTC, NASDAQ, EUR, Silver, Gold")

@bot.message_handler(commands=['signal'])
def signal(m):
    bot.reply_to(m, "Считаю сигналы, сек...")
    bot.send_message(m.chat.id, all_signals())

@bot.message_handler(func=lambda m: True)
def echo(m):
    bot.reply_to(m, f"Ты написал: {m.text}\nНапиши /signal")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"Bot is running")
    def log_message(self, *args): pass

def run_server():
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), Handler).serve_forever()

threading.Thread(target=run_server, daemon=True).start()
bot.infinity_polling()
