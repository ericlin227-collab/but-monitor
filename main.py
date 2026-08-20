import os
import time
import requests
import pandas as pd
import yfinance as yf
from threading import Thread
from flask import Flask

# 建立 Flask 服務
app = Flask('')

@app.route('/')
def home():
    return "BTC Monitor is running!"


@app.route('/test')
def test():
    send_tg_alert("🧪 *【系統測試通知】*\n\nRender 與 Telegram 連線正常，雲端監控運作中！")
    return "Test alert sent!"

def run_flask():
    # 自動讀取 Render 環境變數的 PORT，若無則預設 10000
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)

# ================= 你的 Telegram 資訊 =================
TELEGRAM_TOKEN = "8981169080:AAFuLtc4Ex-4QMyxAaTDFpfHHqi0nS_RtD4"
CHAT_ID = "7626359689"
# =========================================================

SYMBOL = "BTC-USD"
EMA_PERIOD = 200
LOOKBACK = 12

def send_tg_alert(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"}
    try:
        requests.post(url, json=payload)
    except Exception as e:
        print(f"推送失敗: {e}")

def run_monitor():
    df = yf.download(SYMBOL, period="5d", interval="15m", progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.columns = [str(col).lower() for col in df.columns]
    
    df['ema'] = df['close'].ewm(span=EMA_PERIOD, adjust=False).mean()
    df['prior_low'] = df['low'].shift(1).rolling(window=LOOKBACK).min()
    
    n = len(df)
    if n < EMA_PERIOD:
        return
        
    i = n - 2
    
    is_uptrend = df.iloc[i-1]['close'] > df.iloc[i-1]['ema']
    swept_ssl = df.iloc[i-1]['low'] < df.iloc[i-1]['prior_low']
    
    if swept_ssl and is_uptrend:
        c1_high = df.iloc[i-1]['high']
        c3_low = df.iloc[i+1 if i+1 < n else i]['low']
        
        if df.iloc[i]['close'] > df.iloc[i]['open'] and c3_low > c1_high:
            sweep_low = df.iloc[i-1]['low']
            entry = (c3_low + c1_high) / 2
            sl = sweep_low
            risk = entry - sl
            
            if risk > 0:
                tp1 = entry + risk
                tp2 = entry + (risk * 2.0)
                
                msg = (
                    f"🚨 *【BTC 15M 觸發做多訊號】*\n\n"
                    f"🔹 *建議進場 (FVG 50%)*: `{entry:.2f}`\n"
                    f"🔻 *止損價 (Sweep低點)*: `{sl:.2f}`\n"
                    f"🛡️ *TP1 (1:1 拉保本)*: `{tp1:.2f}`\n"
                    f"🏆 *TP2 (1:2 止盈)*: `{tp2:.2f}`\n\n"
                    f"📲 請開啟 TradingView 確認圖表後於交易所掛單！"
                )
                print("發現符合模型訊號，發送推播中...")
                send_tg_alert(msg)

def monitor_loop():
    print("🟢 監控模型已成功啟動！(每 5 分鐘自動掃描一次)")
    while True:
        try:
            run_monitor()
        except Exception as e:
            print(f"掃描異常: {e}")
        time.sleep(300)

if __name__ == "__main__":
    Thread(target=run_flask).start()
    monitor_loop()
