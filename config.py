"""
Upstox Professional Trading Platform - Configuration
=====================================================

Setup Instructions:
1. Go to https://account.upstox.com/developer/apps
2. Create a new app with:
   - App Name: TradingPlatform (or any name)
   - Redirect URI: http://127.0.0.1:5000/callback
3. Copy API Key and API Secret below

SDK Reference: sdk-reference/ (local SDK used)
Docs: sdk-reference/docs/
"""

# ==================== API CREDENTIALS ====================
API_KEY = "8ca8f047-ef05-4c48-835a-fc974aa9d63b"
API_SECRET = "g0bjsqn8eo"
# REDIRECT_URI must match EXACTLY what's in Upstox Developer Console
REDIRECT_URI = "http://127.0.0.1:5000/callback"

# ==================== DEFAULT INSTRUMENT ====================
# Format: EXCHANGE|SYMBOL or EXCHANGE|ISIN
#
# Examples:
#   NSE Indices:
#     - "NSE_INDEX|Nifty 50"
#     - "NSE_INDEX|Nifty Bank"
#     - "NSE_INDEX|NIFTY FIN SERVICE"
#
#   NSE Equity:
#     - "NSE_EQ|INE002A01018"  (Reliance)
#     - "NSE_EQ|INE040A01034"  (HDFC Bank)
#     - "NSE_EQ|INE009A01021"  (Infosys)
#     - "NSE_EQ|INE467B01029"  (TCS)
#
#   NSE F&O:
#     - "NSE_FO|NIFTY25JANFUT"
#     - "NSE_FO|NIFTY25JAN24500CE"

DEFAULT_INSTRUMENT_KEY = "NSE_INDEX|Nifty 50"

# ==================== MARKET HOURS (IST) ====================
MARKET_OPEN_HOUR = 9
MARKET_OPEN_MINUTE = 15
MARKET_CLOSE_HOUR = 15
MARKET_CLOSE_MINUTE = 30

# ==================== SERVER CONFIGURATION ====================
AUTH_SERVER_PORT = 5000    # OAuth callback port (must match REDIRECT_URI)
WEB_SERVER_PORT = 8080     # Main app server port
FRONTEND_DEV_PORT = 3000   # React dev server port

# ==================== TRADING MODE ====================
# Set to True for READ-ONLY mode (no orders, no transactions)
# Set to False to enable live trading (use with caution!)
READ_ONLY_MODE = True  # IMPORTANT: Keep True for safety

# ==================== TELEGRAM NOTIFICATIONS ====================
# To enable:
# 1. Create bot via @BotFather on Telegram
# 2. Get chat_id: message bot, visit https://api.telegram.org/bot<TOKEN>/getUpdates
# 3. Set TELEGRAM_ENABLED = True

TELEGRAM_ENABLED = True
TELEGRAM_BOT_TOKEN = "8571116375:AAEHegIBuzpvRwsMHMzR9ZF9yk3ZQqkzBBI"
TELEGRAM_CHAT_IDS = ["745831096"]

# ==================== TRADING STRATEGIES ====================
# Enable/disable trading strategies
STRATEGIES_ENABLED = {
    'rsi_cross_30': False,     # Buy when RSI crosses above 30
    'rsi_cross_70': False,     # Sell when RSI crosses below 70
    'ema_crossover': False,   # EMA 9/21 crossover
    'range_breakout': True,  # Consolidation breakout
}

# ==================== DATA INTERVALS ====================
# Supported intervals for historical data
SUPPORTED_INTERVALS = [
    '1minute',   # Intraday only (30 days history)
    '5minute',   # Derived from 1minute
    '15minute',  # Derived from 1minute
    '30minute',  # Direct API (1 year history)
    '1hour',     # Derived from 30minute
    'day',       # Direct API (10+ years history)
    'week',      # Direct API
    'month',     # Direct API
]

# Data duration limits per interval (days)
INTERVAL_HISTORY_LIMITS = {
    '1minute': 30,
    '30minute': 365,
    'day': 3650,
    'week': 3650,
    'month': 3650,
}
