"""
Technical Analysis Engine
Analyzes BTC and ETH on all timeframes.
Returns direction (UP/DOWN) and confidence score (0-100).
"""

import pandas as pd
import numpy as np
import ta


def analyze_technical(df: pd.DataFrame, direction_hint: str = None) -> dict:
    """
    Full technical analysis on OHLCV data.
    Returns confidence score 0-100 and direction.
    """
    signals = []
    close  = df["close"]
    high   = df["high"]
    low    = df["low"]
    volume = df["volume"]

    # 1. EMA Stack (20/50/200)
    ema20  = ta.trend.EMAIndicator(close, 20).ema_indicator()
    ema50  = ta.trend.EMAIndicator(close, 50).ema_indicator()
    ema200 = ta.trend.EMAIndicator(close, 200).ema_indicator()
    if ema20.iloc[-1] > ema50.iloc[-1] > ema200.iloc[-1]:
        signals.append(("EMA Stack", "UP", 2))
    elif ema20.iloc[-1] < ema50.iloc[-1] < ema200.iloc[-1]:
        signals.append(("EMA Stack", "DOWN", 2))

    # 2. RSI
    rsi = ta.momentum.RSIIndicator(close, 14).rsi().iloc[-1]
    if rsi < 30:
        signals.append(("RSI Oversold", "UP", 2))
    elif rsi > 70:
        signals.append(("RSI Overbought", "DOWN", 2))
    elif rsi < 45:
        signals.append(("RSI Bearish Zone", "DOWN", 1))
    elif rsi > 55:
        signals.append(("RSI Bullish Zone", "UP", 1))

    # 3. MACD
    macd = ta.trend.MACD(close)
    macd_diff      = macd.macd_diff().iloc[-1]
    macd_diff_prev = macd.macd_diff().iloc[-2]
    if macd_diff > 0 and macd_diff_prev <= 0:
        signals.append(("MACD Crossover UP", "UP", 2))
    elif macd_diff < 0 and macd_diff_prev >= 0:
        signals.append(("MACD Crossover DOWN", "DOWN", 2))
    elif macd_diff > 0:
        signals.append(("MACD Bullish", "UP", 1))
    elif macd_diff < 0:
        signals.append(("MACD Bearish", "DOWN", 1))

    # 4. Bollinger Bands
    bb     = ta.volatility.BollingerBands(close, 20, 2)
    bb_pct = bb.bollinger_pband().iloc[-1]
    if bb_pct < 0.05:
        signals.append(("BB Lower Band", "UP", 2))
    elif bb_pct > 0.95:
        signals.append(("BB Upper Band", "DOWN", 2))

    # 5. Stochastic RSI
    stoch   = ta.momentum.StochRSIIndicator(close, 14, 3, 3)
    stoch_k = stoch.stochrsi_k().iloc[-1]
    stoch_d = stoch.stochrsi_d().iloc[-1]
    if stoch_k < 0.2 and stoch_k > stoch_d:
        signals.append(("Stoch RSI Oversold Cross", "UP", 2))
    elif stoch_k > 0.8 and stoch_k < stoch_d:
        signals.append(("Stoch RSI Overbought Cross", "DOWN", 2))

    # 6. Volume Analysis
    vol_sma = volume.rolling(20).mean().iloc[-1]
    if float(volume.iloc[-1]) > vol_sma * 1.5:
        signals.append(("Volume Surge", "CONFIRM", 1))

    # 7. ADX (trend strength)
    adx     = ta.trend.ADXIndicator(high, low, close, 14)
    adx_val = adx.adx().iloc[-1]
    if adx_val > 25:
        signals.append(("ADX Trending", "CONFIRM", 1))

    # 8. Ichimoku Cloud
    ich    = ta.trend.IchimokuIndicator(high, low, 9, 26, 52)
    span_a = ich.ichimoku_a().iloc[-1]
    span_b = ich.ichimoku_b().iloc[-1]
    price  = float(close.iloc[-1])
    if price > max(span_a, span_b):
        signals.append(("Above Ichimoku Cloud", "UP", 2))
    elif price < min(span_a, span_b):
        signals.append(("Below Ichimoku Cloud", "DOWN", 2))

    # 9. Support/Resistance
    recent_high = float(high.tail(20).max())
    recent_low  = float(low.tail(20).min())
    if price <= recent_low * 1.002:
        signals.append(("Near Support", "UP", 2))
    elif price >= recent_high * 0.998:
        signals.append(("Near Resistance", "DOWN", 2))

    # 10. Candlestick patterns
    last_open  = float(df["open"].iloc[-1])
    last_close = float(df["close"].iloc[-1])
    last_high  = float(df["high"].iloc[-1])
    last_low   = float(df["low"].iloc[-1])
    body        = abs(last_close - last_open)
    upper_wick  = last_high - max(last_open, last_close)
    lower_wick  = min(last_open, last_close) - last_low
    if body > 0:
        if lower_wick > body * 2 and upper_wick < body:
            signals.append(("Hammer Candle", "UP", 2))
        if upper_wick > body * 2 and lower_wick < body:
            signals.append(("Shooting Star", "DOWN", 2))

    # Calculate final score
    up_score   = sum(w for _, d, w in signals if d == "UP")
    down_score = sum(w for _, d, w in signals if d == "DOWN")
    confirm    = sum(w for _, d, w in signals if d == "CONFIRM")

    total = up_score + down_score
    if total == 0:
        return {
            "direction": "NEUTRAL", "confidence": 0,
            "signals": signals, "rsi": rsi, "adx": adx_val, "price": price,
        }

    if up_score > down_score:
        direction = "UP"
        raw_conf  = up_score / total
    else:
        direction = "DOWN"
        raw_conf  = down_score / total

    confidence = min(100, int(raw_conf * 100) + (confirm * 5))

    return {
        "direction":  direction,
        "confidence": confidence,
        "up_score":   up_score,
        "down_score": down_score,
        "signals":    signals,
        "rsi":        round(rsi, 1),
        "adx":        round(adx_val, 1),
        "price":      price,
    }
