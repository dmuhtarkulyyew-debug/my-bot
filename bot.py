import os
import time
import threading
import telebot
from telebot import types
import yfinance as yf
import pandas as pd

TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

ASSETS = {
    "BTC": "BTC-USD",
    "NASDAQ": "NQ=F",
    "EUR/USD": "EURUSD=X",
    "SILVER": "SI=F",
    "GOLD": "GC=F",
}

users = set()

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
            return f"{name}: ❌ Нет данных"
        close = df['Close']
        if isinstance(close, pd.DataFrame):
            close = close.iloc[:, 0]
        close = close.values.flatten()
        close = pd.Series(close)
        r = rsi(close).iloc[-1]
        ema50 = close.ewm(span=50).mean().iloc[-1]
        price = float(close.iloc[-1])
        if r < 30 and price > ema50:
            sig, emoji = "BUY 🟢", "🟢"
            sl, tp = price*0.99, price*1.02
        elif r > 70 and price < ema50:
            sig, emoji = "SELL 🔴", "🔴"
            sl, tp = price*1.01, price*0.98
        elif price > ema50:
            sig, emoji = "BUY (слабый) 🟡", "🟡"
            sl, tp = price*0.99, price*1.015
        else:
            sig, emoji = "SELL (слабый) 🟡", "🟡"
            sl, tp = price*1.01, price*0.985
        return f"{name} {emoji} {sig}\nЦена: {price:.2f}\nTP: {tp:.2f} | SL: {sl:.2f}\nRSI: {r:.1f}"
    except Exception as e:
        return f"{name}: ❌ Ошибка: {e}"

def send_all_signals(chat_id):
    bot.send_message(chat_id, "⏳ Считаю сигналы...", reply_markup=get_keyboard())
    for name, ticker in ASSETS.items():
        bot.send_message(chat_id, get_signal(name, ticker))

@bot.message_handler(commands=['start'])
def start(m):
    users.add(m.chat.id)
    bot.send_message(m.chat.id, "Привет! Нажми кнопку 👇\nАвто-сигналы каждый час включены ✅", reply_markup=get_keyboard())

@bot.message_handler(commands=['signal'])
def signal(m):
    users.add(m.chat.id)
    send_all_signals(m.chat.id)

@bot.callback_query_handler(func=lambda c: c.data == "signals")
def on_button(c):
    users.add(c.message.chat.id)
    bot.answer_callback_query(c.id, "Считаю...")
    send_all_signals(c.message.chat.id)

def auto_loop():
    while True:
        time.sleep(3600)
        for uid in list(users):
            try:
                bot.send_message(uid, "⏰ Авто-сигнал каждый час:")
                for name, ticker in ASSETS.items():
                    bot.send_message(uid, get_signal(name, ticker))
            except Exception as e:
                print(f"Auto error: {e}")

threading.Thread(target=auto_loop, daemon=True).start()
print("Bot is running...")
bot.infinity_polling()
