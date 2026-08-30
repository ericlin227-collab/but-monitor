import os
import time
import requests
import pandas as pd
import ccxt

# ================= 配置區域 =================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

exchange = ccxt.okx({'enableRateLimit': True})
SYMBOL = 'BTC/USDT:USDT'
TIMEFRAME = '15m'

last_alert_candle_time = None

# ================= 訊息推播 =================
def send_telegram_message(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("❌ 缺少 Telegram Token 或 Chat ID")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print(f"❌ 發送 Telegram 訊息失敗: {e}")

# ================= 資料抓取與分析 =================
def fetch_kline_data():
    ohlcv = exchange.fetch_ohlcv(SYMBOL, timeframe=TIMEFRAME, limit=100)
    df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms')
    return df

def check_signal():
    global last_alert_candle_time
    try:
        df = fetch_kline_data()
        n = len(df)
        if n < 5:
            return

        # 以倒數第 2 根（剛走完收盤的 K 線）進行運算
        i = n - 2
        candle_time = df.iloc[i]['timestamp']

        if last_alert_candle_time == candle_time:
            return

        # 核心條件判斷
        swept_ssl = df.iloc[i-1]['low'] < df.iloc[i-2]['low']
        is_uptrend = df.iloc[i-1]['close'] > df.iloc[i-1]['open']
        is_bullish = df.iloc[i]['close'] > df.iloc[i]['open']

        if swept_ssl and is_uptrend and is_bullish:
            sl = df.iloc[i-1]['low']
            c1_high = df.iloc[i-1]['high']
            c3_low = df.iloc[i+1 if i+1 < n else i]['low']
            
            # FVG 缺口檢查與進場點計算
            if c3_low > c1_high:
                entry = (c3_low + c1_high) / 2.0
                risk = entry - sl
                
                # 至少美金 $50 的風險距離才觸發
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
    # 啟動時立即發送一則測試訊息
    send_telegram_message("🧪 <b>【系統測試通知】</b>\nBTC 15M SMC 盯盤機器人已啟動，Telegram 通知功能完全正常！")
    
    while True:
        try:
            check_signal()
        except Exception as e:
            print(f"❌ 主迴圈捕獲異常: {e}")
        
        time.sleep(30)  # 每 30 秒輪詢一次

if __name__ == "__main__":
    monitor_loop()
