from flask import Flask
import threading
import os
import json
import requests
import yfinance as yf
import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is alive"

def run_flask():
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

threading.Thread(target=run_flask, daemon=True).start()

TOKEN = os.environ.get("9006586728:AAHkKJPobkrmyzxSnDmSR8sRK7glePwXjmw")
PORTFOLIO_FILE = "portfolio.json"

def load_portfolio():
    if os.path.exists(PORTFOLIO_FILE):
        try:
            with open(PORTFOLIO_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_portfolio(data):
    with open(PORTFOLIO_FILE, "w") as f:
        json.dump(data, f)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я бот портфеля.\n"
        "Команды:\n"
        "/status - статус бота\n"
        "/portfolio - мой портфель\n"
        "/price AAPL - цена акции\n"
        "/crypto BTC - цена крипты"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Бот работает ✅\nFlask: OK\nRender: Live")

async def portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_portfolio()
    if not data:
        await update.message.reply_text("Портфель пустой")
        return
    text = "Твой портфель:\n"
    for k, v in data.items():
        text += f"{k}: {v}\n"
    await update.message.reply_text(text)

async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Напиши: /price AAPL")
        return
    ticker = context.args[0].upper()
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period="1d")
        if hist.empty:
            await update.message.reply_text(f"Не нашел {ticker}")
            return
        p = hist["Close"].iloc[-1]
        await update.message.reply_text(f"{ticker}: ${p:.2f}")
    except Exception as e:
        await update.message.reply_text(f"Ошибка: {e}")

async def crypto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Напиши: /crypto BTC")
        return
    coin = context.args[0].lower()
    mapping = {"btc": "bitcoin", "eth": "ethereum", "sol": "solana", "doge": "dogecoin"}
    coin_id = mapping.get(coin, coin)
    try:
        r = requests.get(f"https://api.coingecko.com/api/v3/simple/price?ids={coin_id}&vs_currencies=usd", timeout=10)
        data = r.json()
        p = data[coin_id]["usd"]
        await update.message.reply_text(f"{coin.upper()}: ${p}")
    except Exception as e:
        await update.message.reply_text(f"Ошибка: {e}")

def main():
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("portfolio", portfolio))
    application.add_handler(CommandHandler("price", price))
    application.add_handler(CommandHandler("crypto", crypto))
    print("Bot started...")
    application.run_polling()

if __name__ == "__main__":
    main()
