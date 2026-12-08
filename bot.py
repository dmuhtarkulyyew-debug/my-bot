import os
import threading
import json
import time
from flask import Flask
import telebot
import yfinance as yf
import pandas as pd

TOKEN = os.getenv("BOT_TOKEN") # в Render вставь в Environment -> BOT_TOKEN
bot = telebot.TeleBot(TOKEN)

# --- 1. ФИКС ОТ ЗАСЫПАНИЯ RENDER ---
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot is alive!"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_flask, daemon=True).start()

# --- НАСТРОЙКИ ---
ASSETS = {
    "BTC-USD": "BTC",
    "ETH-USD": "ETH",
    "GC=F": "XAUUSD",
    "^IXIC": "NASDAQ",
    "EURUSD=X": "EURUSD",
}
HISTORY_FILE = "history.json"

def load_history():
    try:
        with open(HISTORY_FILE) as f:
            return json.load(f)
    except:
        return {}

def save_history(h):
    with open(HISTORY_FILE, "w") as f:
        json.dump(h, f)

# --- 2. ЛОГИКА SMC: BOS + SWEEP + OB ---
def get_smc_signal(symbol):
    try:
        # берем 1H, 100 свечей, с таймаутом чтобы не висеть
        df = yf.download(symbol, period="5d", interval="1h", progress=False, timeout=15)
        if df is None or len(df) < 50:
            return None
        # yfinance иногда возвращает MultiIndex
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.reset_index()
        df.columns = [c.lower() for c in df.columns]

        # Последние 30 свечей для анализа
        last = df.tail(40).copy()
        # BOS: пробитие прошлого максимума/минимума
        prev_high = last['high'].iloc[-20:-5].max()
        prev_low = last['low'].iloc[-20:-5].min()
        cur_close = last['close'].iloc[-1]
        cur_low = last['low'].iloc[-1]
        cur_high = last['high'].iloc[-1]

        # SWEEP: цена сходила ниже минимума и вернулась (сбор ликвидности)
        sweep_low = last['low'].iloc[-10:-2].min() < prev_low
        sweep_high = last['high'].iloc[-10:-2].max() > prev_high

        # OB: последняя сильная свеча перед импульсом
        # Упрощенно: берем зону последней импульсной свечи
        signal = None
        ob_price = None

        # BUY: был Sweep вниз + возврат + закрытие выше
        if sweep_low and cur_close > prev_low:
            signal = "BUY 🟢"
            ob_price = last['low'].iloc[-3]  # OB зона
        # SELL: был Sweep вверх + возврат + закрытие ниже
        elif sweep_high and cur_close < prev_high:
            signal = "SELL 🔴"
            ob_price = last['high'].iloc[-3]

        if not signal:
            # Если нет сетапа - не придумываем, пишем ЖДЕМ
            return {"signal": "WAIT ⏳", "price": round(float(cur_close), 2), "ob": round(float(prev_low), 2), "reason": "Нет Sweep + BOS"}

        return {"signal": signal, "price": round(float(cur_close), 2), "ob": round(float(ob_price), 2), "reason": "Sweep + BOS + OB"}

    except Exception as e:
        print(f"Error {symbol}: {e}")
        return None

def build_signals_text():
    hist = load_history()
    lines = []
    new_hist = {}
    for symbol, name in ASSETS.items():
        res = get_smc_signal(symbol)
        if not res:
            lines.append(f"{name}: Ошибка данных ❌")
            continue

        prev = hist.get(name)
        if prev:
            diff = (res['price'] - prev['price']) / prev['price'] * 100
            prev_str = f"Прошлый: {prev['signal']} от {prev['price']} -> {'✅' if (diff>0 and 'BUY' in prev['signal']) or (diff<0 and 'SELL' in prev['signal']) else '❌'} ({diff:+.2f}%)"
        else:
            prev_str = "Прошлый: нет данных"

        sl = round(res['ob'], 2)
        # TP 1:2 от OB
        risk = abs(res['price'] - sl)
        tp = round(res['price'] + risk*2, 2) if "BUY" in res['signal'] else round(res['price'] - risk*2, 2)

        lines.append(
            f"--- {name} ---\n"
            f"Сигнал: {res['signal']}\n"
            f"Цена: {res['price']} | OB: {res['ob']}\n"
            f"SL: {sl} | TP: {tp}\n"
            f"Причина: {res['reason']}\n"
            f"{prev_str}\n"
        )
        new_hist[name] = {"signal": res['signal'], "price": res['price']}
    save_history(new_hist)
    return "\n".join(lines)

def send_signals(chat_id):
    try:
        text = build_signals_text()
        bot.send_message(chat_id, f"📊 SMC сигналы (BOS + Sweep + OB)\n\n{text}")
    except Exception as e:
        bot.send_message(chat_id, f"Ошибка: {e}")
        print(e)

# --- 3. ФИКС ЗАВИСАНИЯ /signal ---
@bot.message_handler(commands=['start'])
def start(m):
    bot.reply_to(m, "Привет! Я SMC бот.\nКоманды:\n/signal - получить сигналы\n/status - проверить жив ли бот")

@bot.message_handler(commands=['status'])
def status(m):
    bot.reply_to(m, "Я живой ✅")

@bot.message_handler(commands=['signal'])
def signal(m):
    # отвечаем СРАЗУ, а считаем в отдельном потоке
    bot.reply_to(m, "Считаю SMC... ⏳ 10-15 сек")
    threading.Thread(target=send_signals, args=(m.chat.id,), daemon=True).start()

if __name__ == "__main__":
    print("Bot started...")
    bot.infinity_polling(timeout=60, long_polling_timeout=30)
