import os
import time
import requests
import pandas as pd
import yfinance as yf
from threading import Thread
from flask import Flask

# ==========================================
# 1. 建立 Flask 輕量服務 (供 Render / Keep Alive 使用)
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
    """發送 Telegram 訊息"""
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TG_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code != 200:
            print(f"Telegram 發送失敗: {response.text}")
    except Exception as e:
        print(f"Telegram 發送異常: {str(e)}")

# ==========================================
# 3. SMC 策略核心與監控邏輯
# ==========================================
def check_smc_signal():
    """抓取 BTC 數據並計算 SMC 訊號"""
    try:
        # 抓取最近的 BTC-USD 15M K 線資料
        df = yf.download('BTC-USD', interval='15m', period='3d', progress=False)
        if df.empty:
            print("無法取得 K 線資料")
            return

        # 整理欄位名稱
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0].lower() for col in df.columns]
        else:
            df.columns = [col.lower() for col in df.columns]

        n = len(df)
        if n < 5:
            return

        # 以最新完成的 K 線進行運算 (索引 i)
        i = n - 2 

        # 計算條件判斷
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

                # --------------------------------------------------
                # 防錯過濾邏輯：過濾微小震動雜訊
                # --------------------------------------------------
                if risk > 0:
                    # 防錯衛兵：止損距離小於 $50 美金視為微小震動雜訊，不發送通知
                    if risk < 50:
                        print(f"⚠️ 訊號過濾：止損距離僅 ${risk:.2f} USDT，屬微小震動雜訊，不發送通知。")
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

                        print("發現符合模型訊號，發送推播中...")
                        send_tg_alert(msg)

    except Exception as e:
        print(f"計算訊號時發生錯誤: {str(e)}")

def monitor_loop():
    """主循環：每 5 分鐘掃描一次"""
    print("🟢 監控模型已成功啟動！（每 5 分鐘自動掃描一次）")
    while True:
        try:
            check_smc_signal()
        except Exception as e:
            print(f"掃描異常: {str(e)}")
        time.sleep(300)  # 每 300 秒 (5分鐘) 執行一次

# ==========================================
# 4. 程式啟動入口
# ==========================================
if __name__ == "__main__":
    # 啟動背景 Flask 服務
    Thread(target=run_flask).start()
    # 啟動主監控循環
    monitor_loop()
