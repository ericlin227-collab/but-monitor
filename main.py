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

# ================= 測試兼除錯網頁 =================
@app.route('/')
def debug_page():
    # 1. 檢查環境變數
    token_status = "✅ 有抓到" if TELEGRAM_BOT_TOKEN else "❌ 未設定 (None)"
    chat_id_status = "✅ 有抓到" if TELEGRAM_CHAT_ID else "❌ 未設定 (None)"
    
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return f"""
        <h1>❌ 環境變數設定缺失！</h1>
        <p><b>TELEGRAM_BOT_TOKEN:</b> {token_status}</p>
        <p><b>TELEGRAM_CHAT_ID:</b> {chat_id_status}</p>
        <p>👉 請至 Render -> Environment 補上這兩組 Key 與 Value。</p>
        """

    # 2. 嘗試發送 Telegram 訊息並擷取回應
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": "🧪 【網頁除錯測試】Telegram 連線成功！", "parse_mode": "HTML"}
    
    try:
        res = requests.post(url, json=payload, timeout=10)
        res_data = res.json()
        
        if res.status_code == 200 and res_data.get("ok"):
            return "<h1>✅ Telegram 訊息發送成功！請檢查手機。</h1>"
        else:
            return f"""
            <h1>❌ Telegram API 回傳錯誤！</h1>
            <p><b>HTTP Status:</b> {res.status_code}</p>
            <p><b>Telegram 回應:</b> {res_data}</p>
            """
    except Exception as e:
        return f"<h1>❌ 連線異常:</h1><p>{str(e)}</p>"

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
                    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
                    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML"}
                    requests.post(url, json=payload, timeout=10)
                    last_alert_candle_time = candle_time

    except Exception as e:
        print(f"❌ 訊號掃描異常: {e}")

def monitor_loop():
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
