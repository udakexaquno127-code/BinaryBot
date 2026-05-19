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
import time
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv

load_dotenv()

DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "")

from signal_generator import scan_all
from trade_monitor    import check_expired_trades, register_trade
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

    send_alert(
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"🚀 BINARYBOT ONLINE\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Assets: BTC + ETH\n"
        f"Timeframes: 10min 30min 1H 1D\n"
        f"Min Confidence: 70%\n"
        f"Risk: 5% per trade\n"
        f"⚡ Scanning 24/7\n"
        f"━━━━━━━━━━━━━━━━━━━━━"
    )

    last_stats_time = datetime.now(timezone.utc)
    pause_until     = None
    fired_signals: set[str] = set()

    while True:
        try:
            now = datetime.now(timezone.utc)

            # Check pause timer
            if pause_until and now < pause_until:
                remaining = int((pause_until - now).total_seconds() / 60)
                print(f"[{pkt_now()}] Paused — {remaining}min remaining")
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

            # Check max open trades
            j          = load_journal()
            open_count = len([t for t in j["trades"] if t.get("outcome") is None])
            if open_count >= MAX_TRADES:
                print(f"[{pkt_now()}] Max trades open ({open_count}) — waiting")
                time.sleep(30)
                continue

            # Scan all assets and timeframes
            print(f"[{pkt_now()}] Scanning BTC + ETH across all timeframes...")
            signals = scan_all()

            for sig in signals:
                sig_key = f"{sig['asset']}_{sig['timeframe']}_{sig['direction']}"

                if sig_key in fired_signals:
                    continue

                amount   = get_trade_amount()
                trade_id = record_trade_open(
                    sig["asset"], sig["direction"], sig["timeframe"], amount
                )
                register_trade(
                    trade_id, sig["asset"], sig["direction"],
                    sig["timeframe"], sig["price"], amount,
                )
                send_alert(signal_message(sig, amount))
                fired_signals.add(sig_key)

                print(
                    f"  ✅ Signal: {sig['asset']} {sig['direction']} "
                    f"{sig['timeframe']} | {sig['confidence']}%"
                )

            if not signals:
                print(f"[{pkt_now()}] No signals found this scan")

            # Clear fired signals after 20 to allow re-entry
            if len(fired_signals) > 20:
                fired_signals.clear()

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
