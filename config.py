# Account
BALANCE          = 22.0      # USD starting balance
RISK_PCT         = 0.05      # 5% per trade = $1.10
MAX_TRADES       = 8         # Max 1 per asset-timeframe combo (2 assets x 4 TFs)
MAX_DAILY_TRADES = 10        # Stop after 10 trades/day
MAX_CONSEC_LOSS  = 3         # Pause after 3 consecutive losses
PAYOUT_PCT       = 0.80      # 80% payout on win
MIN_CONFIDENCE   = 70        # Minimum 70% confidence to signal

# Timeframes
TIMEFRAMES = ["10min", "30min", "1H", "1D"]

# Assets
ASSETS = ["BTC", "ETH"]

# Discord
DISCORD_WEBHOOK = ""  # set in .env

# Scan
SCAN_INTERVAL_SECONDS = 60  # scan every 60 seconds
