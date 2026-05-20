"""
Binary Signal Generator
========================
Combines technical + fundamental analysis.
Only fires when confidence >= MIN_CONFIDENCE (70%).
Fires immediately when opportunity found — no fixed intervals.
"""

from data_fetcher import (
    fetch_ohlcv, fetch_fear_greed, fetch_funding_rate,
    fetch_news_sentiment, fetch_btc_dominance, fetch_liquidations,
)
from analyzer import analyze_technical
from config import MIN_CONFIDENCE, ASSETS, TIMEFRAMES


def generate_signal(asset: str, timeframe: str) -> dict:
    """
    Full analysis pipeline for one asset + timeframe.
    Returns signal dict with direction, confidence, and reasons.
    """
    df = fetch_ohlcv(asset, timeframe, limit=200)
    if df is None or len(df) < 50:
        return {"signal": False}

    tech = analyze_technical(df)
    if tech["direction"] == "NEUTRAL" or tech["confidence"] < 40:
        return {"signal": False}

    direction = tech["direction"]

    confirmations = 0
    contradictions = 0
    reasons = []

    # Fear & Greed
    fg = fetch_fear_greed()
    fg_signal = "UP" if fg["signal"] == "BUY" else "DOWN" if fg["signal"] == "SELL" else None
    if fg_signal == direction:
        confirmations += 1
        reasons.append(f"Fear&Greed: {fg['label']} ({fg['value']}) ✅")
    elif fg_signal and fg_signal != direction:
        contradictions += 1
        reasons.append(f"Fear&Greed: {fg['label']} ({fg['value']}) ⚠️")

    # Funding Rate
    fr = fetch_funding_rate(asset)
    fr_signal = "UP" if fr["signal"] == "BUY" else "DOWN" if fr["signal"] == "SELL" else None
    if fr_signal == direction:
        confirmations += 1
        reasons.append(f"Funding Rate: {fr['rate']:.4f} ✅")
    elif fr_signal and fr_signal != direction:
        contradictions += 1
        reasons.append(f"Funding Rate: {fr['rate']:.4f} ⚠️")

    # News Sentiment
    news = fetch_news_sentiment(asset)
    news_signal = "UP" if news["signal"] == "BUY" else "DOWN" if news["signal"] == "SELL" else None
    if news_signal == direction:
        confirmations += 1
        reasons.append(f"News: {news['bullish']}↑ {news['bearish']}↓ ✅")
    elif news_signal and news_signal != direction:
        contradictions += 1
        reasons.append(f"News: {news['bullish']}↑ {news['bearish']}↓ ⚠️")

    # Liquidations
    liq = fetch_liquidations(asset)
    liq_signal = "UP" if liq["signal"] == "BUY" else "DOWN" if liq["signal"] == "SELL" else None
    if liq_signal == direction:
        confirmations += 1
        reasons.append(f"Liquidations: confirms {direction} ✅")

    # BTC Dominance (for ETH only)
    if asset == "ETH":
        dom = fetch_btc_dominance()
        if dom["dominance"] > 55 and direction == "DOWN":
            confirmations += 1
            reasons.append(f"BTC Dom: {dom['dominance']}% (ETH bearish) ✅")
        elif dom["dominance"] < 45 and direction == "UP":
            confirmations += 1
            reasons.append(f"BTC Dom: {dom['dominance']}% (ETH bullish) ✅")

    # Block only if 2+ fundamentals disagree AND outnumber confirmations
    # (1 contradicting source shouldn't cancel a strong technical signal)
    if contradictions >= 2 and contradictions > confirmations:
        return {"signal": False, "reason": "Too many contradictions"}

    final_confidence = min(100, tech["confidence"] + confirmations * 5)

    if final_confidence < MIN_CONFIDENCE:
        return {"signal": False, "reason": f"Confidence {final_confidence}% < {MIN_CONFIDENCE}%"}

    return {
        "signal":         True,
        "asset":          asset,
        "timeframe":      timeframe,
        "direction":      direction,
        "confidence":     final_confidence,
        "price":          tech["price"],
        "rsi":            tech["rsi"],
        "adx":            tech["adx"],
        "reasons":        reasons,
        "tech_score":     f"{tech['up_score']}↑ {tech['down_score']}↓",
        "confirmations":  confirmations,
        "contradictions": contradictions,
    }


def scan_all() -> list[dict]:
    """
    Scan all assets and timeframes.
    Returns list of valid signals found (confidence >= MIN_CONFIDENCE).
    """
    found = []
    for asset in ASSETS:
        for tf in TIMEFRAMES:
            try:
                result = generate_signal(asset, tf)
                if result.get("signal"):
                    found.append(result)
            except Exception as e:
                print(f"  [{asset} {tf}] Error: {e}")
    return found
