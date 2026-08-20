import time
import requests
import pandas as pd
import yfinance as yf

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
    # 1. 擷取最新 15M K線數據
    df = yf.download(SYMBOL, period="5d", interval="15m", progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.columns = [str(col).lower() for col in df.columns]
    
    # 2. 計算 EMA 200 與前低
    df['ema'] = df['close'].ewm(span=EMA_PERIOD, adjust=False).mean()
    df['prior_low'] = df['low'].shift(1).rolling(window=LOOKBACK).min()
    
    n = len(df)
    if n < EMA_PERIOD:
        return
        
    i = n - 2  # 最新收盤的 15M K線
    
    # 3. 模型邏輯判斷
    # 條件 A：EMA 200 上方 (順勢)
    is_uptrend = df.iloc[i-1]['close'] > df.iloc[i-1]['ema']
    
    # 條件 B：Sweep SSL (掃蕩前低流動性)
    swept_ssl = df.iloc[i-1]['low'] < df.iloc[i-1]['prior_low']
    
    if swept_ssl and is_uptrend:
        c1_high = df.iloc[i-1]['high']
        c3_low = df.iloc[i+1 if i+1 < n else i]['low']
        
        # 條件 C：FVG (Gap 形成) + 強勢陽線
        if df.iloc[i]['close'] > df.iloc[i]['open'] and c3_low > c1_high:
            sweep_low = df.iloc[i-1]['low']
            entry = (c3_low + c1_high) / 2
            sl = sweep_low
            risk = entry - sl
            
            if risk > 0:
                tp1 = entry + risk
                tp2 = entry + (risk * 2.0)
                
                # 觸發警報訊息格式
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

print("🟢 監控模型已成功啟動！(每 5 分鐘自動掃描一次)")

# 4. 無窮迴圈：每 5 分鐘掃描一次
while True:
    try:
        run_monitor()
    except Exception as e:
        print(f"掃描異常: {e}")
    time.sleep(300)
