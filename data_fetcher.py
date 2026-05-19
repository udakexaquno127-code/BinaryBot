"""
Data Fetcher — all external data sources for BinaryBot.
"""

import requests
import pandas as pd
import ccxt


def fetch_ohlcv(asset: str, timeframe: str, limit: int = 200) -> pd.DataFrame:
    """Fetch OHLCV from MEXC via ccxt."""
    exchange = ccxt.mexc()
    symbol = f"{asset}/USDT"
    tf_map = {"15min": "15m", "30min": "30m", "1H": "1h", "1D": "1d"}
    ohlcv = exchange.fetch_ohlcv(symbol, tf_map[timeframe], limit=limit)
    df = pd.DataFrame(ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
    return df


def fetch_fear_greed() -> dict:
    """Fear & Greed Index from alternative.me."""
    try:
        r = requests.get("https://api.alternative.me/fng/?limit=1", timeout=5)
        data = r.json()["data"][0]
        return {
            "value": int(data["value"]),
            "label": data["value_classification"],
            "signal": "BUY" if int(data["value"]) < 30 else "SELL" if int(data["value"]) > 70 else "NEUTRAL",
        }
    except Exception:
        return {"value": 50, "label": "Neutral", "signal": "NEUTRAL"}


def fetch_funding_rate(asset: str) -> dict:
    """Funding rate from Binance — positive = longs paying = bearish signal."""
    try:
        symbol = f"{asset}USDT"
        r = requests.get(
            f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={symbol}&limit=1",
            timeout=5,
        )
        rate = float(r.json()[0]["fundingRate"])
        signal = "SELL" if rate > 0.001 else "BUY" if rate < -0.001 else "NEUTRAL"
        return {"rate": rate, "signal": signal}
    except Exception:
        return {"rate": 0, "signal": "NEUTRAL"}


def fetch_news_sentiment(asset: str) -> dict:
    """News sentiment from CryptoPanic free API."""
    try:
        r = requests.get(
            f"https://cryptopanic.com/api/v1/posts/?auth_token=free&currencies={asset}&kind=news&limit=20",
            timeout=5,
        )
        posts = r.json().get("results", [])
        bullish = sum(
            1 for p in posts
            if p.get("votes", {}).get("positive", 0) > p.get("votes", {}).get("negative", 0)
        )
        bearish = sum(
            1 for p in posts
            if p.get("votes", {}).get("negative", 0) > p.get("votes", {}).get("positive", 0)
        )
        total = bullish + bearish
        if total == 0:
            return {"sentiment": 0.5, "signal": "NEUTRAL", "bullish": 0, "bearish": 0}
        score = bullish / total
        signal = "BUY" if score > 0.6 else "SELL" if score < 0.4 else "NEUTRAL"
        return {
            "sentiment": round(score, 2),
            "signal": signal,
            "bullish": bullish,
            "bearish": bearish,
        }
    except Exception:
        return {"sentiment": 0.5, "signal": "NEUTRAL", "bullish": 0, "bearish": 0}


def fetch_btc_dominance() -> dict:
    """BTC dominance from CoinGecko — rising dominance = BTC up, alts down."""
    try:
        r = requests.get("https://api.coingecko.com/api/v3/global", timeout=5)
        dom = r.json()["data"]["market_cap_percentage"]["btc"]
        return {"dominance": round(dom, 2)}
    except Exception:
        return {"dominance": 50.0}


def fetch_liquidations(asset: str) -> dict:
    """Liquidation levels from Coinglass."""
    try:
        r = requests.get(
            f"https://open-api.coinglass.com/public/v2/liquidation_ex?symbol={asset}USDT&interval=h1",
            timeout=5,
        )
        data = r.json().get("data", {})
        buy_liq = float(data.get("buyVolUsd", 0))
        sell_liq = float(data.get("sellVolUsd", 0))
        signal = (
            "BUY" if sell_liq > buy_liq * 1.5
            else "SELL" if buy_liq > sell_liq * 1.5
            else "NEUTRAL"
        )
        return {"buy_liquidations": buy_liq, "sell_liquidations": sell_liq, "signal": signal}
    except Exception:
        return {"buy_liquidations": 0, "sell_liquidations": 0, "signal": "NEUTRAL"}
