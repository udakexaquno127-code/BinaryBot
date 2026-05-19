"""Discord alert system for BinaryBot."""
import requests
import os


def send_alert(msg: str) -> bool:
    webhook = os.environ.get("DISCORD_WEBHOOK", "")
    if not webhook:
        safe = msg.encode("ascii", errors="replace").decode("ascii")
        print(f"[Discord] {safe}")
        return False
    try:
        r = requests.post(webhook, json={"content": msg}, timeout=5)
        return r.status_code == 204
    except Exception:
        return False


def signal_message(sig: dict, amount: float, total_wins: int, total_losses: int) -> str:
    d_emoji = "🟢" if sig["direction"] == "UP" else "🔴"
    reasons = "\n".join(f"> {r}" for r in sig["reasons"][:4])
    total   = total_wins + total_losses
    wr      = round(total_wins / total * 100, 1) if total else 0.0
    return (
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"⚡ BINARY SIGNAL\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"{d_emoji} **{sig['asset']} {sig['direction']}** | {sig['timeframe']}\n"
        f"> Confidence: {sig['confidence']}%\n"
        f"> Price: ${sig['price']:,.2f}\n"
        f"> Trade: ${amount:.2f}\n"
        f"> RSI: {sig['rsi']} | ADX: {sig['adx']}\n"
        f"> Tech: {sig['tech_score']}\n"
        f"{reasons}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 All Time: {total_wins}W / {total_losses}L ({wr}% WR)\n"
        f"━━━━━━━━━━━━━━━━━━━━━"
    )


def outcome_message(
    asset: str, direction: str, tf: str, outcome: str, pnl: float, balance: float,
    total_wins: int, total_losses: int,
) -> str:
    emoji = "🏆 WIN" if outcome == "WIN" else "💔 LOSS"
    total = total_wins + total_losses
    wr    = round(total_wins / total * 100, 1) if total else 0.0
    return (
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"{emoji}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"{asset} {direction} | {tf}\n"
        f"> P&L: ${pnl:+.2f}\n"
        f"> Balance: ${balance:.2f}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 All Time: {total_wins}W / {total_losses}L ({wr}% WR)\n"
        f"━━━━━━━━━━━━━━━━━━━━━"
    )


def pause_message(reason: str) -> str:
    return f"⛔ TRADING PAUSED\n> {reason}"


def stats_message(stats: dict) -> str:
    return (
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 PERFORMANCE\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Balance: ${stats['balance']:.2f}\n"
        f"Trades: {stats['total']} | W: {stats['wins']} | L: {stats['losses']}\n"
        f"Win Rate: {stats['win_rate']}%\n"
        f"Total P&L: ${stats['total_pnl']:+.2f}\n"
        f"━━━━━━━━━━━━━━━━━━━━━"
    )
