from flask import Flask
import threading
import os
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot is alive"
def run_flask():
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
threading.Thread(target=run_flask, daemon=True).start()import os
import json
import yfinance as yf
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
HISTORY_FILE = "history.json"

ASSETS = {
    "GC=F": "XAUUSD (Золото)",
    "SI=F": "XAGUSD (Серебро)",
    "EURUSD=X": "EUR/USD",
    "GBPUSD=X": "GBP/USD",
    "NQ=F": "NASDAQ",
    "BTC-USD": "BTC/USD",
}

def get_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_history(data):
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(data, f)
    except Exception:
        pass

def get_smc_signal(symbol):
    try:
        df = yf.download(symbol, period="5d", interval="1h", progress=False, auto_adjust=True)
        if df is None or len(df) < 20:
            return {"signal": "WAIT ⏳", "price": 0, "ob": 0, "sl": 0, "tp1": 0, "tp2": 0, "tp3": 0, "tp4": 0, "reason": "Нет данных", "prev_signal": "WAIT ⏳", "prev_price": 0, "prev_change": 0}
        try:
            df.columns = df.columns.droplevel(1)
        except Exception:
            pass
        df = df.dropna()
        price = round(float(df["Close"].iloc[-1]), 2)
        # ATR 14 - для нормального SL
        high_low = df["High"] - df["Low"]
        high_close = (df["High"] - df["Close"].shift()).abs()
        low_close = (df["Low"] - df["Close"].shift()).abs()
        tr = high_low.combine(high_close, max).combine(low_close, max)
        atr = float(tr.tail(14).mean())
        if atr == 0 or atr != atr:
            atr = price * 0.001
        highs = df["High"].tail(20)
        lows = df["Low"].tail(20)
        swing_high = float(highs.max())
        swing_low = float(lows.min())
        last_high = float(df["High"].iloc[-2])
        last_low = float(df["Low"].iloc[-2])
        swept_low = float(df["Low"].iloc[-1]) < swing_low
        swept_high = float(df["High"].iloc[-1]) > swing_high
        bos_up = price > last_high
        bos_down = price < last_low
        hist = get_history()
        prev = hist.get(symbol, {"signal": "WAIT ⏳", "price": price})
        prev_signal = prev.get("signal", "WAIT ⏳")
        prev_price = prev.get("price", price)
        prev_change = ((price - prev_price) / prev_price * 100) if prev_price else 0
        if swept_low and bos_up:
            ob = round(swing_low, 2)
            sl = round(ob - atr * 0.5, 2)
            risk = abs(price - sl)
            tp1 = round(price + risk * 2, 2)
            tp2 = round(price + risk * 3, 2)
            tp3 = round(price + risk * 4, 2)
            tp4 = round(price + risk * 5, 2)
            return {"signal": "BUY 🟢", "price": price, "ob": ob, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3, "tp4": tp4, "reason": f"Sweep Low {swing_low} + BOS up | ATR {round(atr,2)}", "prev_signal": prev_signal, "prev_price": prev_price, "prev_change": prev_change}
        if swept_high and bos_down:
            ob = round(swing_high, 2)
            sl = round(ob + atr * 0.5, 2)
            risk = abs(price - sl)
            tp1 = round(price - risk * 2, 2)
            tp2 = round(price - risk * 3, 2)
            tp3 = round(price - risk * 4, 2)
            tp4 = round(price - risk * 5, 2)
            return {"signal": "SELL 🔴", "price": price, "ob": ob, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3, "tp4": tp4, "reason": f"Sweep High {swing_high} + BOS down | ATR {round(atr,2)}", "prev_signal": prev_signal, "prev_price": prev_price, "prev_change": prev_change}
        return {"signal": "WAIT ⏳", "price": price, "ob": 0, "sl": 0, "tp1": 0, "tp2": 0, "tp3": 0, "tp4": 0, "reason": "Нет Sweep + BOS", "prev_signal": prev_signal, "prev_price": prev_price, "prev_change": prev_change}
    except Exception as e:
        return {"signal": "WAIT ⏳", "price": 0, "ob": 0, "sl": 0, "tp1": 0, "tp2": 0, "tp3": 0, "tp4": 0, "reason": f"Ошибка данных: {e}", "prev_signal": "WAIT ⏳", "prev_price": 0, "prev_change": 0}

def build_signals_text():
    lines = []
    new_hist = get_history()
    for symbol, name in ASSETS.items():
        res = get_smc_signal(symbol)
        prev_str = ""
        if res['prev_signal'] != "WAIT ⏳":
            is_win = (res['prev_signal'].startswith("BUY") and res['prev_change'] > 0) or (res['prev_signal'].startswith("SELL") and res['prev_change'] < 0)
            status = "✅" if is_win else "❌"
            prev_str = f"Прошлый: {res['prev_signal']} -> {status} ({res['prev_change']:+.2f}%)"
        if res['signal'] == "WAIT ⏳":
            lines.append(f"--- {name} ---\nСигнал: {res['signal']}\nЦена: {res['price']}\nПричина: {res['reason']}\n{prev_str}\n")
        else:
            lines.append(f"--- {name} ---\nСигнал: {res['signal']}\nЦена: {res['price']} | OB: {res['ob']}\nSL: {res['sl']}\nTP1 (1:2): {res['tp1']}\nTP2 (1:3): {res['tp2']}\nTP3 (1:4): {res['tp3']}\nTP4 (1:5): {res['tp4']}\nПричина: {res['reason']}\n{prev_str}\n")
            new_hist[symbol] = {"signal": res['signal'], "price": res['price']}
    save_history(new_hist)
    return "\n".join(lines)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Команды:\n/status - проверить\n/signal - SMC сигналы")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Я живой ✅")

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Считаю SMC сигналы... ⏳")
    text = build_signals_text()
    await update.message.reply_text(text)

def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("signal", signal))
    print("Bot started")
    app.run_polling()

if __name__ == "__main__":
    main()
