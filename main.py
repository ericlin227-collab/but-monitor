import os
import time
import requests
import pandas as pd
import yfinance as yf
from datetime import datetime
import pytz
from threading import Thread
from flask import Flask

# ==========================================
# 1. 建立 Flask 輕量服務
# ==========================================
app = Flask('')

@app.route('/')
def home():
    return "BTC Monitor is running!"

@app.route('/test')
def test():
    send_tg_alert("🧪 *【系統測試通知】*\n\nBTC 監控機器人運作正常！")
    return "Test alert sent!"

def run_flask():
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port)

# ==========================================
# 2. Telegram 發送訊息設定
# ==========================================
TG_BOT_TOKEN = os.environ.get('TG_BOT_TOKEN', '你的_BOT_TOKEN')
TG_CHAT_ID = os.environ.get('TG_CHAT_ID', '你的_CHAT_ID')

def send_tg_alert(message):
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TG_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"Telegram 發送異常: {str(e)}")

# ==========================================
# 3. 每日 08:00 心跳回報 (Heartbeat)
# ==========================================
last_daily_report_date = None

def check_daily_heartbeat():
    global last_daily_report_date
    tz = pytz.timezone('Asia/Taipei')
    now = datetime.now(tz)
    
    # 判斷是否為早上 8 點且今天尚未發送過
    if now.hour == 8 and last_daily_report_date != now.date():
        try:
            df = yf.download('BTC-USD', interval='5m', period='1d', progress=False)
            current_price = df.iloc[-1]['Close']
            msg = (
                f"🟢 *【系統健康回報】*\n\n"
                f"⏰ 時間：`{now.strftime('%Y-%m-%d %H:%M:%S')}`\n"
                f"📊 當前 BTC 價格：`{current_price:.2f} USDT`\n"
                f"✅ 監控機器人運作中，系統非常健康！"
            )
            send_tg_alert(msg)
            last_daily_report_date = now.date()
        except Exception as e:
            print(f"每日回報觸發失敗: {str(e)}")

# ==========================================
# 4. SMC 策略核心與監控邏輯
# ==========================================
def check_smc_signal():
    try:
        df = yf.download('BTC-USD', interval='15m', period='3d', progress=False)
        if df.empty:
            return

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0].lower() for col in df.columns]
        else:
            df.columns = [col.lower() for col in df.columns]

        n = len(df)
        if n < 5:
            return

        i = n - 2 

        prev_low = df.iloc[i-2]['low']
        swept_ssl = df.iloc[i-1]['low'] < prev_low
        is_uptrend = df.iloc[i-1]['close'] > df.iloc[i-1]['open']

        if swept_ssl and is_uptrend:
            c1_high = df.iloc[i-1]['high']
            c3_low = df.iloc[i+1 if i+1 < n else i]['low']

            if df.iloc[i]['close'] > df.iloc[i]['open']:
                sweep_low = df.iloc[i-1]['low']
                entry = (c3_low + c1_high) / 2
                sl = sweep_low
                risk = entry - sl

                if risk > 0:
                    # 防錯衛兵：止損距離小於 $50 美金視為微小震動雜訊
                    if risk < 50:
                        print(f"⚠️ 訊號過濾：止損距離僅 ${risk:.2f} USDT，不發送通知。")
                    else:
                        tp1 = entry + risk
                        tp2 = entry + (risk * 2.0)

                        msg = (
                            f"🚨 *【BTC 15M 觸發做多訊號】*\n\n"
                            f"🔷 *建議進場 (FVG 50%)*: `{entry:.2f}`\n"
                            f"🔻 *止損價 (Sweep低點)*: `{sl:.2f}`\n"
                            f"🛡️ *TP1 (1:1 拉保本)*: `{tp1:.2f}`\n"
                            f"🏆 *TP2 (1:2 止盈)*: `{tp2:.2f}`\n\n"
                            f"📱 請開啟 TradingView 確認圖表後於交易所掛單！"
                        )
                        send_tg_alert(msg)

    except Exception as e:
        print(f"計算訊號時發生錯誤: {str(e)}")

def monitor_loop():
    print("🟢 監控模型已成功啟動！（包含每日 08:00 健康檢查）")
    while True:
        try:
            check_daily_heartbeat()  # 檢查是否需要發送 08:00 心跳通知
            check_smc_signal()       # 檢查 SMC 交易訊號
        except Exception as e:
            print(f"掃描異常: {str(e)}")
        time.sleep(300)

if __name__ == "__main__":
    Thread(target=run_flask).start()
    monitor_loop()
