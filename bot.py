import os
import telebot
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
            sig, emoji = "LONG 🟢", "🟢"
            sl, tp = price*0.99, price*1.02
        elif r > 70 and price < ema50:
            sig, emoji = "SHORT 🔴", "🔴"
            sl, tp = price*1.01, price*0.98
        elif price > ema50:
            sig, emoji = "LONG (слабый) 🟡", "🟡"
            sl, tp = price*0.99, price*1.015
        else:
            sig, emoji = "SHORT (слабый) 🟡", "🟡"
            sl, tp = price*1.01, price*0.985
        return f"{name} {emoji} {sig}\nЦена: {price:.2f}\nTP: {tp:.2f} | SL: {sl:.2f}\nRSI: {r:.1f}"
    except Exception as e:
        return f"{name}: ❌ Ошибка: {e}"

@bot.message_handler(commands=['start'])
def start(m):
    bot.reply_to(m, "Привет! Отправь /signal")

@bot.message_handler(commands=['signal'])
def signal(m):
    bot.reply_to(m, "⏳ Считаю сигналы...")
    for name, ticker in ASSETS.items():
        bot.send_message(m.chat.id, get_signal(name, ticker))

print("Bot is running...")
bot.infinity_polling()
