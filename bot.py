from flask import Flask
import os
import time
import threading
import telebot
from telebot import types
import yfinance as yf
import pandas as pd

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot is alive!"
def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
threading.Thread(target=run_web, daemon=True).start()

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
history = {}
