import os
import time
import threading
import telebot
from telebot import types
import yfinance as yf
import pandas as pd
from flask import Flask

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is alive!"

@app.route('/health')
def health():
    return "OK"

TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

users = set()
history = {}

ASSETS = {
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "SOL": "SOL-USD",
    "XRP": "XRP-USD",
    "DOGE": "DOGE-USD",
    "ADA": "ADA-USD",
    "AVAX": "AVAX-USD",
    "LINK": "LINK-USD",
    "DOT": "DOT-USD",
    "LTC": "LTC-USD",
    "MATIC": "MATIC-USD",
    "NEAR": "NEAR-USD",
    "ATOM": "ATOM-USD",
    "TRX": "TRX-USD",
    "TON": "TON-USD",
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "USDJPY=X",
    "USD/RUB": "USDRUB=X",
    "GOLD": "GC=F",
    "SILVER": "SI=F",
}

def get_keyboard():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("📊 Сигналы", callback_data="signals"))
    return kb

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def get_signal(name, ticker):
    try:
        df = yf.download(ticker, period="5d", interval="1h", progress=False, auto_adjust=True)
        if df.empty or len(df) < 60:
            return None, f"{name}: ❌ Нет данных"
        close = df['Close']
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        close = close.values.flatten()
        close = pd.Series(close)
        r = float(rsi(close).iloc[-1])
        ema50 = float(close.ewm(span=50).mean().iloc[-1])
        price = float(close.iloc[-1])
        if r < 30:
            rsi_score = (30 - r) / 30 * 50
        elif r > 70:
            rsi_score = (r - 70) / 30 * 50
        else:
            rsi_score = 0
        ema_score = min(abs(price - ema50) / ema50 * 100 * 10, 50)
        strength = int(min(95, max(35, 40 + rsi_score + ema_score)))
        if r < 30 and price > ema50:
            sig, emoji, strong = "BUY", "🟢", True
            sl, tp = price * 0.99, price * 1.02
        elif r > 70 and price < ema50:
            sig, emoji, strong = "SELL", "🔴", True
            sl, tp = price * 1.01, price * 0.98
        elif price > ema50:
            sig, emoji, strong = "BUY (слабый)", "🟡", False
            sl, tp = price * 0.99, price * 1.015
        else:
            sig, emoji, strong = "SELL (слабый)", "🟡", False
            sl, tp = price * 1.01, price * 0.985
        hist_text = ""
        if name in history:
            old_dir, old_price = history[name]
            change = (price - old_price) / old_price * 100
            if old_dir == "BUY":
                if change >= 1.0:
                    mark = "TP ✅"
                elif change <= -0.8:
                    mark = "SL ❌"
                else:
                    mark = "⏳ Ждём"
            else:
                if change <= -1.0:
                    mark = "TP ✅"
                elif change >= 0.8:
                    mark = "SL ❌"
                else:
                    mark = "⏳ Ждём"
            hist_text = f"\n📜 Прошлый: {old_dir} от {old_price:.2f} -> {mark} ({change:+.2f}%)"
        history[name] = ("BUY" if "BUY" in sig else "SELL", price)
        text = f"{name} {emoji} {sig}\nЦена: {price:.2f}\nTP: {tp:.2f} | SL: {sl:.2f}\nRSI: {r:.1f}\n💪 Сила: {strength}%{hist_text}"
        return strong, text
    except Exception as e:
        return None, f"{name}: ❌ Ошибка: {e}"

def send_all_signals(chat_id, only_strong=False):
    bot.send_message(chat_id, "⏳ Считаю сигналы...", reply_markup=get_keyboard())
    for name, ticker in ASSETS.items():
        strong, text = get_signal(name, ticker)
        if only_strong and strong is False:
            continue
        bot.send_message(chat_id, text)

@bot.message_handler(commands=['start'])
def start(m):
    users.add(m.chat.id)
    bot.send_message(m.chat.id, "Привет! Нажми кнопку 👇\nАвто: только сильные сигналы каждый час ✅", reply_markup=get_keyboard())

@bot.message_handler(commands=['signal'])
def signal(m):
    users.add(m.chat.id)
    send_all_signals(m.chat.id, only_strong=False)

@bot.callback_query_handler(func=lambda c: c.data == "signals")
def on_button(c):
    users.add(c.message.chat.id)
    bot.answer_callback_query(c.id, "Считаю...")
    send_all_signals(c.message.chat.id, only_strong=False)

def auto_loop():
    while True:
        time.sleep(3600)
        for uid in list(users):
            try:
                bot.send_message(uid, "⏰ Авто-сигнал (только сильные):")
                for name, ticker in ASSETS.items():
                    strong, text = get_signal(name, ticker)
                    if strong is True:
                        bot.send_message(uid, text)
            except Exception as e:
                print(f"Auto error: {e}")

threading.Thread(target=auto_loop, daemon=True).start()
threading.Thread(target=lambda: app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000))), daemon=True).start()
print("Bot is running...")
bot.infinity_polling()
