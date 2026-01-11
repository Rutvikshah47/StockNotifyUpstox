"""
StockNotify - Production Configuration Template
================================================

INSTRUCTIONS:
1. Copy this file to /opt/stocknotify/config.py
2. Update API_KEY and API_SECRET with your credentials
3. Update REDIRECT_URI to match your domain/IP
4. Update TELEGRAM settings if using notifications

"""

# ==================== API CREDENTIALS ====================
# Get these from https://account.upstox.com/developer/apps
API_KEY = "YOUR_API_KEY_HERE"
API_SECRET = "YOUR_API_SECRET_HERE"

# ==================== REDIRECT URI ====================
# MUST match EXACTLY what's in Upstox Developer Console
# Examples:
#   - http://your-domain.com/callback
#   - http://123.45.67.89/callback
REDIRECT_URI = "http://YOUR_DOMAIN_OR_IP/callback"

# ==================== DEFAULT INSTRUMENT ====================
DEFAULT_INSTRUMENT_KEY = "NSE_INDEX|Nifty 50"

# ==================== MARKET HOURS (IST) ====================
MARKET_OPEN_HOUR = 9
MARKET_OPEN_MINUTE = 15
MARKET_CLOSE_HOUR = 15
MARKET_CLOSE_MINUTE = 30

# ==================== SERVER CONFIGURATION ====================
AUTH_SERVER_PORT = 5000    # OAuth callback port
WEB_SERVER_PORT = 8080     # Main app server port
FRONTEND_DEV_PORT = 3000   # React dev server port (not used in production)

# ==================== TRADING MODE ====================
# IMPORTANT: Keep True for safety unless you want to enable live trading
READ_ONLY_MODE = True

# ==================== TELEGRAM NOTIFICATIONS ====================
# To enable:
# 1. Create bot via @BotFather on Telegram
# 2. Get chat_id: message bot, visit https://api.telegram.org/bot<TOKEN>/getUpdates
TELEGRAM_ENABLED = True
TELEGRAM_BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"
TELEGRAM_CHAT_IDS = ["YOUR_CHAT_ID_HERE"]

# ==================== TRADING STRATEGIES ====================
STRATEGIES_ENABLED = {
    'rsi_cross_30': False,
    'rsi_cross_70': False,
    'ema_crossover': False,
    'range_breakout': True,
}

# ==================== DATA INTERVALS ====================
SUPPORTED_INTERVALS = [
    '1minute', '5minute', '15minute', '30minute',
    '1hour', 'day', 'week', 'month',
]

INTERVAL_HISTORY_LIMITS = {
    '1minute': 30,
    '30minute': 365,
    'day': 3650,
    'week': 3650,
    'month': 3650,
}
