"""
Trade Monitor
==============
Monitors open binary trades.
Checks outcome after timeframe expires.
Records WIN or LOSS automatically.
"""

from datetime import datetime, timezone, timedelta

from discord_alerts import send_alert, outcome_message
from risk_manager import record_trade_close, get_stats
from config import PAYOUT_PCT

TF_MINUTES = {
    "10min": 10,
    "30min": 30,
    "1H":    60,
    "1D":    1440,
}

_open_trades: dict = {}  # trade_id → trade info


def recover_open_trades() -> None:
    """On startup, reload any open trades from the journal into _open_trades.
    Trades whose expiry has already passed are resolved immediately next check."""
    from risk_manager import load_journal
    j = load_journal()
    recovered = 0
    for t in j["trades"]:
        if t.get("outcome") is not None:
            continue
        trade_id = t["id"]
        if trade_id in _open_trades:
            continue
        try:
            open_time  = datetime.fromisoformat(t["open_time"])
            mins       = TF_MINUTES.get(t["timeframe"], 30)
            expires_at = open_time + timedelta(minutes=mins)
            _open_trades[trade_id] = {
                "asset":       t["asset"],
                "direction":   t["direction"],
                "timeframe":   t["timeframe"],
                "entry_price": t.get("price", 0),
                "amount":      t["amount"],
                "expires_at":  expires_at,
            }
            recovered += 1
        except Exception as e:
            print(f"  [Monitor] Could not recover trade {trade_id}: {e}")
    if recovered:
        print(f"  [Monitor] Recovered {recovered} open trade(s) from journal")


def register_trade(
    trade_id: str, asset: str, direction: str,
    timeframe: str, entry_price: float, amount: float,
) -> None:
    """Register a new open trade for monitoring."""
    mins = TF_MINUTES.get(timeframe, 30)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=mins)
    _open_trades[trade_id] = {
        "asset":       asset,
        "direction":   direction,
        "timeframe":   timeframe,
        "entry_price": entry_price,
        "amount":      amount,
        "expires_at":  expires_at,
    }
    print(f"  [Monitor] {trade_id} expires at {expires_at.strftime('%H:%M:%S UTC')}")


def check_expired_trades(webhook: str) -> None:
    """Check if any trades have expired and record outcome."""
    from data_fetcher import fetch_ohlcv

    now     = datetime.now(timezone.utc)
    expired = [(tid, t) for tid, t in list(_open_trades.items()) if now >= t["expires_at"]]

    for trade_id, trade in expired:
        try:
            df            = fetch_ohlcv(trade["asset"], trade["timeframe"], limit=5)
            current_price = float(df["close"].iloc[-1])
            entry_price   = trade["entry_price"]

            if trade["direction"] == "UP":
                won = current_price > entry_price
            else:
                won = current_price < entry_price

            outcome = "WIN" if won else "LOSS"
            amount  = trade["amount"]
            pnl     = round(amount * PAYOUT_PCT, 2) if won else -amount

            record_trade_close(trade_id, outcome, pnl)
            stats = get_stats()

            send_alert(outcome_message(
                trade["asset"], trade["direction"],
                trade["timeframe"], outcome, pnl, stats["balance"],
                stats["wins"], stats["losses"],
            ))

            print(
                f"  [Monitor] {trade_id}: {outcome} | "
                f"P&L: ${pnl:+.2f} | Balance: ${stats['balance']:.2f}"
            )

            del _open_trades[trade_id]

        except Exception as e:
            print(f"  [Monitor] Error checking {trade_id}: {e}")
