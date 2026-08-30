import os
import time
import requests
import pandas as pd
import yfinance as yf
from threading import Thread
from flask import Flask

# ================= 配置區域 =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

SYMBOL = "BTC-USD"
TIMEFRAME = "15m"

last_alert_candle_time = None

app = Flask(__name__)

# 首頁：平時保持乾淨，不會觸發發訊洗版
@app.route('/')
def home():
    return "BTC 15M SMC Monitor is running!"

# 手動測試網址：想測試時，用手機打開 https://btc-monitor-7u0j.onrender.com/test 就會發送測試訊息
@app.route('/test')
def manual_test():
    send_telegram_message("🧪 <b>【手動連線測試】</b>\n盯盤機器人運作正常！")
    return "✅ 已成功發送測試訊息至 Telegram！"

# ================= 訊息推播 =================
def send_telegram_message(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"❌ 發送 Telegram 訊息失敗: {e}")

# ================= 資料抓取與分析 =================
def fetch_kline_data():
    ticker = yf.Ticker(SYMBOL)
    df = ticker.history(period="1d", interval=TIMEFRAME)
    df.reset_index(inplace=True)
    df.rename(columns={
        'Datetime': 'datetime',
        'Open': 'open',
        'High': 'high',
        'Low': 'low',
        'Close': 'close',
        'Volume': 'volume'
    }, inplace=True)
    return df

def check_signal():
    global last_alert_candle_time
    try:
        df = fetch_kline_data()
        n = len(df)
        if n < 5:
            return

        i = n - 2
        candle_time = str(df.iloc[i]['datetime'])

        if last_alert_candle_time == candle_time:
            return

        swept_ssl = df.iloc[i-1]['low'] < df.iloc[i-2]['low']
        is_uptrend = df.iloc[i-1]['close'] > df.iloc[i-1]['open']
        is_bullish = df.iloc[i]['close'] > df.iloc[i]['open']

        if swept_ssl and is_uptrend and is_bullish:
            sl = df.iloc[i-1]['low']
            c1_high = df.iloc[i-1]['high']
            c3_low = df.iloc[i+1 if i+1 < n else i]['low']
            
            if c3_low > c1_high:
                entry = (c3_low + c1_high) / 2.0
                risk = entry - sl
                
                if risk >= 50:
                    tp1 = entry + risk
                    tp2 = entry + (risk * 2)

                    msg = (
                        f"🚨 <b>【BTC 15M 觸發做多訊號】</b>\n\n"
                        f"🔷 <b>建議進場 (FVG 50%):</b> {entry:.2f}\n"
                        f"🔻 <b>止損價 (Sweep低點):</b> {sl:.2f}\n"
                        f"🛡️ <b>TP1 (1:1 保本):</b> {tp1:.2f}\n"
                        f"🏆 <b>TP2 (1:2 止盈):</b> {tp2:.2f}\n\n"
                        f"📲 請開啟 TradingView 確認圖表後於交易所掛單！"
                    )
                    send_telegram_message(msg)
                    last_alert_candle_time = candle_time
                    print(f"✅ 成功發送 Telegram 訊號 (K線時間: {candle_time})")

    except Exception as e:
        print(f"❌ 訊號掃描異常: {e}")

# ================= 主監控迴圈 =================
def monitor_loop():
    print("🚀 BTC 15M SMC 監控系統正式啟動...")
    while True:
        try:
            check_signal()
        except Exception as e:
            print(f"❌ 主迴圈異常: {e}")
        time.sleep(30)

t = Thread(target=monitor_loop)
t.daemon = True
t.start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
