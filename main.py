"""
BinaryBot — MEXC BTC/ETH Binary Signal Bot
==========================================
Scans 24/7. Fires signal immediately when confidence >= 70%.
Monitors all open trades. Manages risk automatically.

REQUIRED ENV VARS:
  DISCORD_WEBHOOK   — Discord webhook URL

Run: python main.py
"""

from __future__ import annotations
import os
import sys
import time
import atexit
from datetime import datetime, timezone, timedelta

# Force UTF-8 stdout so emoji in print() don't crash on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from dotenv import load_dotenv

# Use explicit path so the bot works regardless of working directory
_HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_HERE, ".env"))

# PID lock — prevent multiple instances running at once
_PID_FILE = os.path.join(_HERE, "bot.pid")

def _acquire_lock() -> None:
    if os.path.exists(_PID_FILE):
        try:
            old_pid = int(open(_PID_FILE).read().strip())
            import psutil
            if psutil.pid_exists(old_pid):
                print(f"[BinaryBot] Already running (PID {old_pid}). Exiting.")
                sys.exit(1)
        except Exception:
            pass  # stale pid file — overwrite
    with open(_PID_FILE, "w") as f:
        f.write(str(os.getpid()))
    atexit.register(lambda: os.remove(_PID_FILE) if os.path.exists(_PID_FILE) else None)

_acquire_lock()

DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "")

from signal_generator import scan_all
from trade_monitor    import check_expired_trades, register_trade, recover_open_trades
from risk_manager     import (
    get_trade_amount, should_pause, record_trade_open, get_stats, load_journal,
)
from discord_alerts   import send_alert, signal_message, pause_message, stats_message
from config           import SCAN_INTERVAL_SECONDS, MAX_TRADES

PKT = timezone(timedelta(hours=5))


def pkt_now() -> str:
    return datetime.now(PKT).strftime("%I:%M %p PKT").lstrip("0")


def main() -> None:
    print(f"[{pkt_now()}] BinaryBot starting...")
    recover_open_trades()

    send_alert(
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"🚀 BINARYBOT ONLINE\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Assets: BTC + ETH\n"
        f"Timeframes: 10min 30min 1H 1D\n"
        f"Min Confidence: 60%\n"
        f"Risk: 5% per trade\n"
        f"⚡ Scanning 24/7\n"
        f"━━━━━━━━━━━━━━━━━━━━━"
    )

    last_stats_time = datetime.now(timezone.utc)
    pause_until     = None
    # Cooldown per signal key — prevents re-entry before the timeframe expires.
    # Keys: "ASSET_TF_DIR", values: datetime when last fired.
    fired_cooldowns: dict[str, datetime] = {}
    TF_COOLDOWN_MINS = {"10min": 10, "30min": 30, "1H": 60, "1D": 1440}

    while True:
        try:
            now = datetime.now(timezone.utc)

            # Check pause timer
            if pause_until and now < pause_until:
                remaining = int((pause_until - now).total_seconds() / 60)
                print(f"[{pkt_now()}] Paused - {remaining}min remaining")
                time.sleep(60)
                continue
            else:
                pause_until = None

            # Check expired trades first
            check_expired_trades(DISCORD_WEBHOOK)

            # Check risk limits
            paused, reason = should_pause()
            if paused:
                send_alert(pause_message(reason))
                if "consecutive" in reason:
                    pause_until = now + timedelta(minutes=30)
                time.sleep(60)
                continue

            # Build set of already-open asset+timeframe combos to avoid double-entry
            j = load_journal()
            open_trades = [t for t in j["trades"] if t.get("outcome") is None]
            open_combos = {f"{t['asset']}_{t['timeframe']}" for t in open_trades}
            if len(open_trades) >= MAX_TRADES:
                print(f"[{pkt_now()}] Max trades open ({len(open_trades)}) - waiting")
                time.sleep(30)
                continue

            # Scan all assets and timeframes
            print(f"[{pkt_now()}] Scanning BTC + ETH across all timeframes...")
            signals = scan_all()

            for sig in signals:
                sig_key   = f"{sig['asset']}_{sig['timeframe']}_{sig['direction']}"
                combo_key = f"{sig['asset']}_{sig['timeframe']}"

                # Skip if this asset+timeframe already has an open trade
                if combo_key in open_combos:
                    continue

                # Skip if within cooldown for this exact direction (prevents duplicate re-entry)
                cooldown_mins = TF_COOLDOWN_MINS.get(sig["timeframe"], 60)
                last_fired = fired_cooldowns.get(sig_key)
                if last_fired and (now - last_fired).total_seconds() / 60 < cooldown_mins:
                    continue

                amount   = get_trade_amount()
                trade_id = record_trade_open(
                    sig["asset"], sig["direction"], sig["timeframe"], amount, sig["price"]
                )
                register_trade(
                    trade_id, sig["asset"], sig["direction"],
                    sig["timeframe"], sig["price"], amount,
                )
                cur_stats = get_stats()
                send_alert(signal_message(sig, amount, cur_stats["wins"], cur_stats["losses"]))
                fired_cooldowns[sig_key] = now

                print(
                    f"  [SIGNAL] {sig['asset']} {sig['direction']} "
                    f"{sig['timeframe']} | {sig['confidence']}%"
                )

            if not signals:
                print(f"[{pkt_now()}] No signals found this scan")

            # Send hourly stats
            if (now - last_stats_time).total_seconds() >= 3600:
                stats = get_stats()
                send_alert(stats_message(stats))
                last_stats_time = now

            time.sleep(SCAN_INTERVAL_SECONDS)

        except KeyboardInterrupt:
            print(f"\n[{pkt_now()}] Bot stopped.")
            stats = get_stats()
            send_alert(stats_message(stats))
            break
        except Exception as e:
            print(f"[{pkt_now()}] Error: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(30)


if __name__ == "__main__":
    main()
