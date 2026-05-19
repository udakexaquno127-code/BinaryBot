"""
Trade Journal — thin wrapper over the JSON journal for reporting.
"""

import json
import os
from datetime import datetime, timezone

JOURNAL_FILE = os.path.join(os.path.dirname(__file__), "trade_journal.json")


def print_journal() -> None:
    """Print all closed trades to stdout."""
    if not os.path.exists(JOURNAL_FILE):
        print("No journal found.")
        return
    with open(JOURNAL_FILE) as f:
        j = json.load(f)
    trades = j.get("trades", [])
    closed = [t for t in trades if t.get("outcome")]
    print(f"\n{'='*55}")
    print(f"  TRADE JOURNAL  |  Balance: ${j['balance']:.2f}")
    print(f"{'='*55}")
    for t in closed:
        pnl_str = f"${t['pnl']:+.2f}"
        print(
            f"  {t['id']:<35} {t['outcome']:<4}  {pnl_str}"
        )
    wins   = [t for t in closed if t["outcome"] == "WIN"]
    losses = [t for t in closed if t["outcome"] == "LOSS"]
    total_pnl = sum(t["pnl"] for t in closed)
    wr = len(wins) / len(closed) * 100 if closed else 0
    print(f"{'='*55}")
    print(f"  Total: {len(closed)}  W: {len(wins)}  L: {len(losses)}  WR: {wr:.1f}%  P&L: ${total_pnl:+.2f}")
    print(f"{'='*55}\n")


if __name__ == "__main__":
    print_journal()
