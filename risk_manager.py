"""
Risk Management
================
Fixed fractional sizing. NO martingale. Ever.
Pauses after consecutive losses.
"""

import json
import os
from datetime import datetime, timezone

from config import BALANCE, RISK_PCT, MAX_CONSEC_LOSS, MAX_DAILY_TRADES

_DATA_DIR    = os.environ.get("DATA_DIR", os.path.dirname(os.path.abspath(__file__)))
JOURNAL_FILE = os.path.join(_DATA_DIR, "trade_journal.json")


def load_journal() -> dict:
    try:
        if os.path.exists(JOURNAL_FILE):
            with open(JOURNAL_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {
        "trades": [], "balance": BALANCE, "consec_losses": 0,
        "daily_trades": 0, "last_reset_date": "",
    }


def save_journal(j: dict) -> None:
    with open(JOURNAL_FILE, "w") as f:
        json.dump(j, f, indent=2)


def get_trade_amount() -> float:
    """Fixed 5% of current balance. Never doubles."""
    j = load_journal()
    amount = round(j["balance"] * RISK_PCT, 2)
    return max(1.0, amount)


def should_pause() -> tuple[bool, str]:
    """Check if bot should pause trading."""
    j = load_journal()

    if j["consec_losses"] >= MAX_CONSEC_LOSS:
        return True, f"⛔ {MAX_CONSEC_LOSS} consecutive losses — paused for 30 minutes"

    today = datetime.now(timezone.utc).date().isoformat()
    if j.get("last_reset_date") != today:
        j["daily_trades"]    = 0
        j["last_reset_date"] = today
        save_journal(j)

    if j["daily_trades"] >= MAX_DAILY_TRADES:
        return True, f"⛔ Daily trade limit ({MAX_DAILY_TRADES}) reached"

    if j["balance"] < 5.0:
        return True, "⛔ Balance below $5 — stop trading"

    return False, ""


def record_trade_open(
    asset: str, direction: str, timeframe: str, amount: float
) -> str:
    """Record a new trade. Returns trade ID."""
    j = load_journal()
    trade_id = f"{asset}_{direction}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    j["trades"].append({
        "id":        trade_id,
        "asset":     asset,
        "direction": direction,
        "timeframe": timeframe,
        "amount":    amount,
        "open_time": datetime.now(timezone.utc).isoformat(),
        "outcome":   None,
        "pnl":       None,
    })
    j["daily_trades"] += 1
    save_journal(j)
    return trade_id


def record_trade_close(trade_id: str, outcome: str, pnl: float) -> None:
    """Record trade outcome. WIN or LOSS."""
    j = load_journal()

    for t in j["trades"]:
        if t["id"] == trade_id:
            t["outcome"]    = outcome
            t["pnl"]        = pnl
            t["close_time"] = datetime.now(timezone.utc).isoformat()
            break

    j["balance"] = round(j["balance"] + pnl, 2)

    if outcome == "LOSS":
        j["consec_losses"] = j.get("consec_losses", 0) + 1
    else:
        j["consec_losses"] = 0

    save_journal(j)


def get_stats() -> dict:
    """Return performance statistics."""
    j = load_journal()
    trades    = [t for t in j["trades"] if t.get("outcome")]
    wins      = [t for t in trades if t["outcome"] == "WIN"]
    losses    = [t for t in trades if t["outcome"] == "LOSS"]
    total_pnl = sum(t["pnl"] for t in trades)
    win_rate  = len(wins) / len(trades) * 100 if trades else 0
    return {
        "balance":       j["balance"],
        "total":         len(trades),
        "wins":          len(wins),
        "losses":        len(losses),
        "win_rate":      round(win_rate, 1),
        "total_pnl":     round(total_pnl, 2),
        "consec_losses": j.get("consec_losses", 0),
    }
