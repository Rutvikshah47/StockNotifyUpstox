#!/usr/bin/env python3
"""
Upstox Live Trading & Chart System (Full Featured)
===================================================
Ported from Angel One SmartAPI with all features:

Features:
- OAuth2 authentication with token caching
- Historical candle data (1m, 30m, Day, Week, Month)
- Real-time WebSocket streaming
- TradingView-style interactive charts
- Technical indicators (RSI, EMA, MACD)
- Trading strategies with buy/sell signals
- Telegram & WhatsApp notifications
- Symbol search with autocomplete
- Portfolio management
- Order execution
- Market hours filtering
- Auto-refresh with state preservation

Based on: https://github.com/upstox/upstox-python
"""

import os
import sys
import json
import time
import sqlite3
import threading
import webbrowser
from datetime import datetime, timedelta
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
import urllib.request
import urllib.error
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
import pytz

# Logging
from logzero import logger, logfile

# Data processing
import pandas as pd
import numpy as np

# Upstox SDK
import upstox_client
from upstox_client.rest import ApiException

# Local config
import config

# ==================== CONSTANTS ====================
IST = pytz.timezone('Asia/Kolkata')
API_VERSION = "2.0"

# Interval mapping (UI label -> Upstox API interval)
INTERVAL_MAP = {
    '1m': '1minute',
    '30m': '30minute',
    '1D': 'day',
    '1W': 'week',
    '1M': 'month'
}

# Reverse mapping
INTERVAL_TO_LABEL = {v: k for k, v in INTERVAL_MAP.items()}

# Data duration limits per interval (Upstox limits)
INTERVAL_LIMITS = {
    '1minute': 30,    # 30 days max
    '30minute': 365,  # 1 year
    'day': 365,       # 1 year
    'week': 3650,     # 10 years
    'month': 3650     # 10 years
}


# ==================== SETUP LOGGING ====================
log_dir = os.path.join(os.path.dirname(__file__), 'logs', datetime.now().strftime('%Y-%m-%d'))
os.makedirs(log_dir, exist_ok=True)
logfile(os.path.join(log_dir, 'app.log'), maxBytes=10*1024*1024, backupCount=3)


# ==================== TELEGRAM NOTIFIER ====================
class TelegramNotifier:
    """Send Telegram notifications for trading signals"""
    
    ENABLED = False
    BOT_TOKEN = ""
    CHAT_IDS = []
    NOTIFY_ON_BUY = True
    NOTIFY_ON_SELL = True
    MIN_INTERVAL_SECONDS = 60
    _last_notifications = {}
    
    @classmethod
    def configure(cls, bot_token, chat_ids, enabled=True):
        cls.BOT_TOKEN = bot_token
        cls.CHAT_IDS = chat_ids if isinstance(chat_ids, list) else [chat_ids]
        cls.ENABLED = enabled
        if enabled:
            logger.info(f"Telegram notifications enabled for {len(cls.CHAT_IDS)} recipient(s)")
    
    @classmethod
    def test_connection(cls):
        if not cls.ENABLED or not cls.BOT_TOKEN or not cls.CHAT_IDS:
            return False
        
        test_message = "🔔 *Test Notification*\n\nUpstox alerts are working!"
        result = cls.send_message(test_message)
        if result:
            logger.info("✅ Telegram test message sent!")
        return result
    
    @classmethod
    def send_message(cls, message):
        if not cls.ENABLED or not cls.BOT_TOKEN or not cls.CHAT_IDS:
            return False
        
        success_count = 0
        for chat_id in cls.CHAT_IDS:
            try:
                encoded_message = quote(message)
                url = f"https://api.telegram.org/bot{cls.BOT_TOKEN}/sendMessage?chat_id={chat_id}&text={encoded_message}&parse_mode=Markdown"
                
                req = urllib.request.Request(url)
                with urllib.request.urlopen(req, timeout=10) as response:
                    if response.status == 200:
                        success_count += 1
            except Exception as e:
                logger.error(f"Telegram error for {chat_id}: {e}")
        
        return success_count > 0
    
    @classmethod
    def notify_signal(cls, signal_type, symbol, price, strategy, interval, timestamp=None):
        if not cls.ENABLED:
            return False
        
        if signal_type == "BUY" and not cls.NOTIFY_ON_BUY:
            return False
        if signal_type == "SELL" and not cls.NOTIFY_ON_SELL:
            return False
        
        now = time.time()
        key = f"{symbol}_{signal_type}_{interval}"
        last_time = cls._last_notifications.get(key, 0)
        if now - last_time < cls.MIN_INTERVAL_SECONDS:
            return False
        
        cls._last_notifications[key] = now
        
        time_str = datetime.fromtimestamp(timestamp).strftime("%H:%M") if timestamp else datetime.now().strftime("%H:%M")
        
        emoji = "🟢" if signal_type == "BUY" else "🔴"
        message = f"{emoji} *{signal_type}* Signal\n\n"
        message += f"📊 Symbol: {symbol}\n"
        message += f"💰 Price: ₹{price:.2f}\n"
        message += f"📈 Strategy: {strategy}\n"
        message += f"⏱️ Timeframe: {interval}\n"
        message += f"🕐 Time: {time_str}"
        
        return cls.send_message(message)


# ==================== NOTIFICATION MANAGER ====================
class NotificationManager:
    """Unified notification manager"""
    
    _notified_signals = set()
    _is_live_mode = False
    
    @classmethod
    def enable_live_mode(cls):
        cls._is_live_mode = True
        logger.info("📢 Live notifications enabled")
    
    @classmethod
    def mark_existing_signals(cls, all_data, symbol):
        for interval, data in all_data.items():
            if data and data.get('signals'):
                for strategy_name, signals in data['signals'].items():
                    for signal in signals:
                        signal_key = f"{symbol}_{interval}_{signal.get('time')}_{signal.get('text')}"
                        cls._notified_signals.add(signal_key)
        logger.info(f"Marked {len(cls._notified_signals)} existing signals")
    
    @classmethod
    def notify_new_signals(cls, all_data, symbol):
        if not cls._is_live_mode or not TelegramNotifier.ENABLED:
            return
        
        for interval, data in all_data.items():
            if data and data.get('signals'):
                for strategy_name, signals in data['signals'].items():
                    for signal in signals:
                        signal_key = f"{symbol}_{interval}_{signal.get('time')}_{signal.get('text')}"
                        
                        if signal_key not in cls._notified_signals:
                            cls._notified_signals.add(signal_key)
                            
                            signal_type = "BUY" if signal.get("text") == "B" else "SELL"
                            tooltip = signal.get("tooltip", "")
                            price = float(tooltip.split("₹")[1].split()[0]) if "₹" in tooltip else 0
                            strategy = tooltip.split("|")[-1].strip() if "|" in tooltip else strategy_name
                            
                            logger.info(f"🔔 NEW SIGNAL: {signal_type} on {interval} @ ₹{price:.2f}")
                            TelegramNotifier.notify_signal(signal_type, symbol, price, strategy, interval, signal.get("time"))


# ==================== TOKEN STORAGE ====================
class TokenStore:
    """Persist access token to file with daily expiry"""
    
    TOKEN_FILE = os.path.join(os.path.dirname(__file__), 'access_token.json')
    
    @classmethod
    def save(cls, access_token: str):
        data = {
            'access_token': access_token,
            'saved_at': datetime.now(IST).isoformat(),
        }
        with open(cls.TOKEN_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        logger.info("Access token saved")
    
    @classmethod
    def load(cls) -> str:
        if not os.path.exists(cls.TOKEN_FILE):
            return None
        
        try:
            with open(cls.TOKEN_FILE, 'r') as f:
                data = json.load(f)
            
            saved_at = datetime.fromisoformat(data['saved_at'])
            now = datetime.now(IST)
            
            if saved_at.date() == now.date():
                logger.info("Using cached access token")
                return data['access_token']
            else:
                logger.info("Token expired (from different day)")
                return None
        except Exception as e:
            logger.error(f"Error loading token: {e}")
            return None
    
    @classmethod
    def clear(cls):
        if os.path.exists(cls.TOKEN_FILE):
            os.remove(cls.TOKEN_FILE)


# ==================== OAUTH SERVER ====================
class OAuthHandler(BaseHTTPRequestHandler):
    auth_code = None
    
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/callback':
            query = parse_qs(parsed.query)
            if 'code' in query:
                OAuthHandler.auth_code = query['code'][0]
                self._send_success()
            else:
                self._send_error(query.get('error', ['Unknown'])[0])
        else:
            self.send_response(404)
            self.end_headers()
    
    def _send_success(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html; charset=utf-8')
        self.end_headers()
        html = '''
            <html><head><title>Success</title>
            <style>body{font-family:system-ui;display:flex;justify-content:center;align-items:center;height:100vh;margin:0;background:#1a1a2e;color:#fff}
            .card{text-align:center;padding:40px;background:#16213e;border-radius:20px;box-shadow:0 10px 40px rgba(0,0,0,0.3)}
            h1{color:#4ecca3;margin-bottom:10px}p{color:#94a3b8}</style></head>
            <body><div class="card"><h1>&#10003; Authentication Successful</h1><p>You can close this window</p></div>
            <script>setTimeout(()=>window.close(),2000)</script></body></html>
        '''
        self.wfile.write(html.encode('utf-8'))
    
    def _send_error(self, error):
        self.send_response(400)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        self.wfile.write(f'<html><body><h1>Error: {error}</h1></body></html>'.encode())
    
    def log_message(self, format, *args):
        pass


# ==================== DATA STORE ====================
class DataStore:
    """SQLite storage for candle data"""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.join(os.path.dirname(__file__), 'market_data.db')
        self.db_path = db_path
        self.lock = threading.Lock()
        self._init_db()
    
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS candles (
                instrument_key TEXT NOT NULL,
                interval TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume INTEGER DEFAULT 0,
                oi INTEGER DEFAULT 0,
                PRIMARY KEY (instrument_key, interval, timestamp)
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_candles_lookup 
            ON candles(instrument_key, interval, timestamp)
        ''')
        
        conn.commit()
        conn.close()
    
    def save_candles(self, instrument_key: str, interval: str, candles: list):
        if not candles:
            return
        
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            data = []
            for c in candles:
                try:
                    data.append((
                        instrument_key, interval, c[0],
                        float(c[1]), float(c[2]), float(c[3]), float(c[4]),
                        int(c[5]) if len(c) > 5 else 0,
                        int(c[6]) if len(c) > 6 else 0
                    ))
                except:
                    continue
            
            cursor.executemany('''
                INSERT OR REPLACE INTO candles 
                (instrument_key, interval, timestamp, open, high, low, close, volume, oi)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', data)
            
            conn.commit()
            conn.close()
            logger.info(f"Saved {len(data)} candles for {instrument_key} ({interval})")
    
    def get_candles(self, instrument_key: str, interval: str, limit: int = 500) -> list:
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT timestamp, open, high, low, close, volume, oi
                FROM candles 
                WHERE instrument_key = ? AND interval = ?
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (instrument_key, interval, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            return list(reversed(rows))
    
    def close(self):
        pass


# ==================== STRATEGY CONFIG ====================
class StrategyConfig:
    """Trading strategy configuration"""
    
    STRATEGIES = {
        "RSI_CROSS_30": {
            "enabled": True,
            "name": "RSI Cross 30",
            "description": "Buy when RSI crosses above 30",
            "color": "#00ff00",
            "shape": "arrowUp",
            "position": "belowBar"
        },
        "RSI_CROSS_70": {
            "enabled": True,
            "name": "RSI Cross 70 (Sell)",
            "description": "Sell when RSI crosses below 70",
            "color": "#ff0000",
            "shape": "arrowDown",
            "position": "aboveBar"
        },
        "TREND_BREAKOUT_BUY": {
            "enabled": False,
            "name": "Trend Breakout",
            "description": "BUY when EMA9 crosses above EMA21",
            "color": "#00ff00",
            "shape": "arrowUp",
            "position": "belowBar"
        },
        "TREND_BREAKOUT_SELL": {
            "enabled": False,
            "name": "Trend Exit",
            "description": "SELL when EMA9 crosses below EMA21",
            "color": "#ff4444",
            "shape": "arrowDown",
            "position": "aboveBar"
        }
    }
    
    @classmethod
    def enable(cls, strategy_name):
        if strategy_name in cls.STRATEGIES:
            cls.STRATEGIES[strategy_name]["enabled"] = True
    
    @classmethod
    def disable(cls, strategy_name):
        if strategy_name in cls.STRATEGIES:
            cls.STRATEGIES[strategy_name]["enabled"] = False
    
    @classmethod
    def get_enabled_strategies(cls):
        return [name for name, config in cls.STRATEGIES.items() if config["enabled"]]


# ==================== UPSTOX CLIENT ====================
class UpstoxClient:
    """Comprehensive Upstox API client"""
    
    def __init__(self):
        self.configuration = upstox_client.Configuration()
        self.access_token = None
        self.api_client = None
        
        self._user_api = None
        self._history_api = None
        self._quote_api = None
        self._order_api = None
        self._portfolio_api = None
        self._options_api = None
        self._market_api = None
    
    def authenticate(self) -> bool:
        cached = TokenStore.load()
        if cached:
            self.access_token = cached
            self._setup_client()
            if self._verify_token():
                return True
            TokenStore.clear()
        
        logger.info("Starting OAuth authentication...")
        
        server = HTTPServer(('127.0.0.1', config.AUTH_SERVER_PORT), OAuthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        
        auth_url = (
            f"https://api.upstox.com/v2/login/authorization/dialog"
            f"?response_type=code&client_id={config.API_KEY}"
            f"&redirect_uri={quote(config.REDIRECT_URI)}"
        )
        
        print("\n" + "="*60)
        print("  UPSTOX LOGIN REQUIRED")
        print("="*60)
        print(f"\nOpening browser...\nOr visit: {auth_url}\n")
        print("="*60 + "\n")
        
        webbrowser.open(auth_url)
        
        timeout = 300
        start = time.time()
        while time.time() - start < timeout:
            if OAuthHandler.auth_code:
                break
            time.sleep(0.5)
        
        server.shutdown()
        
        if not OAuthHandler.auth_code:
            logger.error("Authentication timeout")
            return False
        
        try:
            login_api = upstox_client.LoginApi()
            response = login_api.token(
                api_version=API_VERSION,
                code=OAuthHandler.auth_code,
                client_id=config.API_KEY,
                client_secret=config.API_SECRET,
                redirect_uri=config.REDIRECT_URI,
                grant_type="authorization_code"
            )
            
            self.access_token = response.access_token
            TokenStore.save(self.access_token)
            self._setup_client()
            
            OAuthHandler.auth_code = None
            logger.info("Authentication successful!")
            return True
            
        except ApiException as e:
            logger.error(f"Token exchange failed: {e}")
            return False
    
    def _setup_client(self):
        self.configuration.access_token = self.access_token
        self.api_client = upstox_client.ApiClient(self.configuration)
    
    def _verify_token(self) -> bool:
        try:
            profile = self.user_api.get_profile(API_VERSION)
            logger.info(f"Logged in as: {profile.data.user_name} ({profile.data.user_id})")
            return True
        except:
            return False
    
    @property
    def user_api(self):
        if not self._user_api:
            self._user_api = upstox_client.UserApi(self.api_client)
        return self._user_api
    
    @property
    def history_api(self):
        if not self._history_api:
            self._history_api = upstox_client.HistoryApi(self.api_client)
        return self._history_api
    
    @property
    def quote_api(self):
        if not self._quote_api:
            self._quote_api = upstox_client.MarketQuoteApi(self.api_client)
        return self._quote_api
    
    @property
    def order_api(self):
        if not self._order_api:
            self._order_api = upstox_client.OrderApi(self.api_client)
        return self._order_api
    
    @property
    def portfolio_api(self):
        if not self._portfolio_api:
            self._portfolio_api = upstox_client.PortfolioApi(self.api_client)
        return self._portfolio_api
    
    @property
    def options_api(self):
        if not self._options_api:
            self._options_api = upstox_client.OptionsApi(self.api_client)
        return self._options_api
    
    @property
    def market_api(self):
        if not self._market_api:
            self._market_api = upstox_client.MarketHolidaysAndTimingsApi(self.api_client)
        return self._market_api
    
    def get_profile(self):
        try:
            return self.user_api.get_profile(API_VERSION)
        except ApiException as e:
            logger.error(f"Get profile error: {e}")
            return None
    
    def get_historical_candles(self, instrument_key: str, interval: str, 
                               to_date: str, from_date: str = None) -> list:
        try:
            if from_date:
                response = self.history_api.get_historical_candle_data1(
                    instrument_key, interval, to_date, from_date, API_VERSION
                )
            else:
                response = self.history_api.get_historical_candle_data(
                    instrument_key, interval, to_date, API_VERSION
                )
            
            if response.status == 'success' and response.data:
                return response.data.candles or []
            return []
        except ApiException as e:
            logger.error(f"Historical data error: {e}")
            return []
    
    def get_intraday_candles(self, instrument_key: str, interval: str = '1minute') -> list:
        try:
            response = self.history_api.get_intra_day_candle_data(
                instrument_key, interval, API_VERSION
            )
            if response.status == 'success' and response.data:
                return response.data.candles or []
            return []
        except ApiException as e:
            logger.error(f"Intraday data error: {e}")
            return []
    
    def get_ltp(self, symbols: list) -> dict:
        try:
            symbol_str = ','.join(symbols)
            response = self.quote_api.ltp(symbol_str, API_VERSION)
            return response.data if response.status == 'success' else {}
        except ApiException as e:
            logger.error(f"LTP error: {e}")
            return {}
    
    def get_holdings(self) -> list:
        try:
            response = self.portfolio_api.get_holdings(API_VERSION)
            return response.data if response.status == 'success' else []
        except ApiException as e:
            logger.error(f"Holdings error: {e}")
            return []
    
    def get_positions(self) -> list:
        try:
            response = self.portfolio_api.get_positions(API_VERSION)
            return response.data if response.status == 'success' else []
        except ApiException as e:
            logger.error(f"Positions error: {e}")
            return []
    
    def place_order(self, instrument_key: str, quantity: int, side: str,
                   order_type: str = 'MARKET', price: float = 0,
                   product: str = 'I', validity: str = 'DAY'):
        try:
            request = upstox_client.PlaceOrderRequest(
                quantity=quantity,
                product=product,
                validity=validity,
                price=price,
                instrument_token=instrument_key,
                order_type=order_type,
                transaction_type=side,
            )
            
            response = self.order_api.place_order(request, API_VERSION)
            logger.info(f"Order placed: {response}")
            return response
        except ApiException as e:
            logger.error(f"Place order error: {e}")
            return None
    
    def get_order_book(self) -> list:
        try:
            response = self.order_api.get_order_book(API_VERSION)
            return response.data if response.status == 'success' else []
        except ApiException as e:
            logger.error(f"Order book error: {e}")
            return []
    
    def get_market_status(self, exchange: str = 'NSE') -> dict:
        try:
            response = self.market_api.get_market_status(exchange)
            return response.data if response.status == 'success' else {}
        except ApiException as e:
            logger.error(f"Market status error: {e}")
            return {}


# ==================== LIVE DATA STREAMER ====================
class LiveDataStreamer:
    """Real-time market data via WebSocket"""
    
    def __init__(self, client: UpstoxClient, instrument_key: str):
        self.client = client
        self.instrument_key = instrument_key
        self.streamer = None
        self.running = False
        self.callbacks = []
        self.last_tick = None
    
    def add_callback(self, callback):
        self.callbacks.append(callback)
    
    def start(self):
        if not self.client.api_client:
            logger.error("Client not authenticated")
            return False
        
        try:
            self.streamer = upstox_client.MarketDataStreamerV3(
                api_client=self.client.api_client,
                instrumentKeys=[self.instrument_key],
                mode="full"
            )
            
            self.streamer.on("open", self._on_open)
            self.streamer.on("message", self._on_message)
            self.streamer.on("error", self._on_error)
            self.streamer.on("close", self._on_close)
            
            self.streamer.auto_reconnect(True, 10, 5)
            
            self.running = True
            self.streamer.connect()
            
            logger.info(f"WebSocket started for {self.instrument_key}")
            return True
        except Exception as e:
            logger.error(f"WebSocket start failed: {e}")
            return False
    
    def stop(self):
        self.running = False
        if self.streamer:
            try:
                self.streamer.disconnect()
            except:
                pass
    
    def _on_open(self):
        logger.info("WebSocket connected")
    
    def _on_message(self, message):
        try:
            if 'feeds' in message:
                for key, feed in message['feeds'].items():
                    if 'ff' in feed and 'marketFF' in feed['ff']:
                        market = feed['ff']['marketFF']
                        
                        self.last_tick = {
                            'timestamp': datetime.now(IST),
                            'ltp': float(market.get('ltpc', {}).get('ltp', 0)),
                            'volume': int(market.get('marketOHLC', {}).get('ohlc', [{}])[0].get('volume', 0)),
                        }
                        
                        for callback in self.callbacks:
                            try:
                                callback(self.last_tick)
                            except Exception as e:
                                logger.error(f"Callback error: {e}")
        except Exception as e:
            logger.error(f"Message parse error: {e}")
    
    def _on_error(self, error):
        logger.error(f"WebSocket error: {error}")
    
    def _on_close(self):
        logger.info("WebSocket closed")


# ==================== LIVE CHART ====================
class LiveChart:
    """Full-featured chart with strategies and indicators"""
    
    TIMEFRAMES = {
        "1m": "1minute",
        "30m": "30minute",
        "1D": "day",
        "1W": "week",
        "1M": "month"
    }
    
    def __init__(self, data_store: DataStore, instrument_key: str, auto_refresh_seconds: int = 30):
        self.data_store = data_store
        self.instrument_key = instrument_key
        self.all_data = {}
        self.auto_refresh_seconds = auto_refresh_seconds
    
    def _calculate_rsi(self, closes: pd.Series, period: int = 14) -> pd.Series:
        delta = closes.diff()
        gain = delta.where(delta > 0, 0).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
    def _get_data_for_interval(self, interval: str, limit: int = 500):
        candles = self.data_store.get_candles(self.instrument_key, interval, limit)
        
        if not candles:
            return None
        
        df = pd.DataFrame(candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume', 'oi'])
        
        # Parse timestamps and convert to Unix
        IST_OFFSET = 5 * 3600 + 30 * 60
        timestamps = []
        for ts in df['timestamp']:
            try:
                if 'T' in str(ts):
                    dt = datetime.fromisoformat(str(ts).replace('Z', '+00:00'))
                else:
                    dt = datetime.strptime(str(ts), "%Y-%m-%d")
                timestamps.append(int(dt.timestamp()) + IST_OFFSET)
            except:
                timestamps.append(0)
        
        df['unix_time'] = timestamps
        df = df[df['unix_time'] > 0]
        
        if len(df) < 2:
            return None
        
        # Calculate RSI
        df['rsi'] = self._calculate_rsi(df['close'])
        
        # Calculate EMAs
        df['ema9'] = df['close'].ewm(span=9, adjust=False).mean()
        df['ema21'] = df['close'].ewm(span=21, adjust=False).mean()
        
        # Previous values for signals
        df['prev_rsi'] = df['rsi'].shift(1)
        df['prev_high'] = df['high'].shift(1)
        df['prev_low'] = df['low'].shift(1)
        
        # Strategy signals
        df['RSI_CROSS_30'] = (df['prev_rsi'] <= 30) & (df['rsi'] > 30) & (df['close'] > df['prev_high'])
        df['RSI_CROSS_70'] = (df['prev_rsi'] >= 70) & (df['rsi'] < 70) & (df['close'] < df['prev_low'])
        df['TREND_BREAKOUT_BUY'] = (df['ema9'].shift(1) <= df['ema21'].shift(1)) & (df['ema9'] > df['ema21'])
        df['TREND_BREAKOUT_SELL'] = (df['ema9'].shift(1) >= df['ema21'].shift(1)) & (df['ema9'] < df['ema21'])
        
        # Build output data
        candle_data = []
        volume_data = []
        rsi_data = []
        
        for _, row in df.iterrows():
            candle_data.append({
                "time": int(row['unix_time']),
                "open": float(row['open']),
                "high": float(row['high']),
                "low": float(row['low']),
                "close": float(row['close'])
            })
            
            volume_data.append({
                "time": int(row['unix_time']),
                "value": int(row['volume']),
                "color": "#26a69a" if row['close'] >= row['open'] else "#ef5350"
            })
            
            if pd.notna(row['rsi']):
                rsi_data.append({
                    "time": int(row['unix_time']),
                    "value": float(row['rsi'])
                })
        
        # Generate signals
        signals_by_strategy = {}
        for strategy_name, config in StrategyConfig.STRATEGIES.items():
            if strategy_name not in df.columns:
                continue
            
            is_buy = config.get("position") == "belowBar"
            signal_type = "BUY" if is_buy else "SELL"
            
            strategy_signals = []
            for _, row in df.iterrows():
                if row.get(strategy_name, False):
                    strategy_signals.append({
                        "time": int(row['unix_time']),
                        "position": config.get("position", "belowBar"),
                        "color": config.get("color", "#00ff00"),
                        "shape": config.get("shape", "arrowUp"),
                        "text": "B" if is_buy else "S",
                        "tooltip": f"{signal_type} @ ₹{row['close']:.2f} | {config.get('name', strategy_name)}"
                    })
            
            if strategy_signals:
                signals_by_strategy[strategy_name] = strategy_signals
        
        return {
            "candles": candle_data,
            "volume": volume_data,
            "rsi": rsi_data,
            "signals": signals_by_strategy
        }
    
    def load_all_timeframes(self, limit: int = 500):
        for tf_label, tf_interval in self.TIMEFRAMES.items():
            data = self._get_data_for_interval(tf_interval, limit)
            if data:
                self.all_data[tf_interval] = data
                total_signals = sum(len(s) for s in data.get('signals', {}).values())
                logger.info(f"Loaded {len(data['candles'])} candles for {tf_label} ({total_signals} signals)")
    
    def save_html(self, filename: str = "chart.html", title: str = ""):
        if not self.all_data:
            logger.warning("No data to save")
            return
        
        html = self._generate_html(title or self.instrument_key.split('|')[-1])
        
        filepath = os.path.join(os.path.dirname(__file__), filename)
        with open(filepath, 'w') as f:
            f.write(html)
        
        logger.info(f"Chart saved: {filepath}")
    
    def _generate_html(self, title: str) -> str:
        all_data_json = json.dumps(self.all_data)
        
        # Strategy config for UI
        strategy_config = {
            name: {
                "enabled": config["enabled"],
                "name": config["name"],
                "color": config["color"],
                "description": config["description"]
            }
            for name, config in StrategyConfig.STRATEGIES.items()
        }
        strategy_config_json = json.dumps(strategy_config)
        
        # Determine default interval (prefer one with data)
        default_interval = "day"
        for interval in ["1minute", "30minute", "day", "week"]:
            if interval in self.all_data and self.all_data[interval].get('candles'):
                default_interval = interval
                break
        
        # Timeframe buttons
        tf_buttons = ""
        for label, interval in self.TIMEFRAMES.items():
            active = "active" if interval == default_interval else ""
            has_data = "has-data" if interval in self.all_data else ""
            tf_buttons += f'<button class="tf-btn {active} {has_data}" data-interval="{interval}">{label}</button>'
        
        # Strategy buttons
        strategy_buttons = ""
        for name, config in StrategyConfig.STRATEGIES.items():
            active = "active" if config["enabled"] else ""
            short_name = name.replace("_", " ").title()[:15]
            color = config["color"]
            strategy_buttons += f'<button class="strategy-btn {active}" data-strategy="{name}" style="border-color: {color};" title="{config["description"]}">{short_name}</button>'
        
        return f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - Upstox Chart</title>
    <script src="https://unpkg.com/lightweight-charts@4.1.0/dist/lightweight-charts.standalone.production.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        html, body {{ height: 100%; background: #131722; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; overflow: hidden; }}
        
        #header {{
            background: linear-gradient(180deg, #1e222d 0%, #131722 100%);
            padding: 10px 20px;
            border-bottom: 1px solid #2a2e39;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 10px;
        }}
        
        .header-left {{ display: flex; align-items: center; gap: 15px; }}
        .title {{ color: #58a6ff; font-size: 18px; font-weight: 600; }}
        
        .timeframe-selector {{ display: flex; gap: 4px; }}
        .tf-btn {{
            background: #2a2e39;
            border: 1px solid #363a45;
            color: #787b86;
            padding: 6px 12px;
            font-size: 12px;
            font-weight: 500;
            cursor: pointer;
            border-radius: 4px;
            transition: all 0.2s;
        }}
        .tf-btn:hover {{ background: #363a45; color: #d1d4dc; }}
        .tf-btn.active {{ background: #2962ff; border-color: #2962ff; color: #fff; }}
        .tf-btn:not(.has-data) {{ opacity: 0.4; }}
        
        .toolbar {{ display: flex; gap: 4px; padding-left: 15px; border-left: 1px solid #363a45; }}
        .tool-btn {{
            background: #2a2e39;
            border: 1px solid #363a45;
            color: #787b86;
            padding: 6px 10px;
            font-size: 12px;
            cursor: pointer;
            border-radius: 4px;
            transition: all 0.15s;
        }}
        .tool-btn:hover {{ background: #363a45; color: #d1d4dc; }}
        .tool-btn.active {{ background: #2962ff; color: white; border-color: #2962ff; }}
        
        .strategy-toolbar {{
            display: flex;
            gap: 4px;
            padding-left: 15px;
            border-left: 1px solid #363a45;
        }}
        .strategy-btn {{
            background: #1e222d;
            border: 2px solid #363a45;
            color: #787b86;
            padding: 4px 8px;
            font-size: 10px;
            cursor: pointer;
            border-radius: 4px;
            transition: all 0.15s;
            opacity: 0.5;
        }}
        .strategy-btn:hover {{ opacity: 0.8; color: #d1d4dc; }}
        .strategy-btn.active {{ opacity: 1; color: white; background: #2a2e39; }}
        
        .price-info {{
            display: flex;
            gap: 15px;
            color: #787b86;
            font-size: 12px;
        }}
        .price-info span {{ display: flex; align-items: center; gap: 4px; }}
        .price-info .label {{ color: #787b86; }}
        .price-info .value {{ color: #d1d4dc; font-weight: 500; font-family: 'SF Mono', monospace; }}
        .price-info .up {{ color: #26a69a; }}
        .price-info .down {{ color: #ef5350; }}
        
        #chart-container {{ width: 100%; height: calc(100vh - 60px); }}
        
        .current-tf {{ color: #2962ff; font-size: 11px; margin-left: 10px; }}
        
        .signal-tooltip {{
            position: absolute;
            padding: 8px 12px;
            background: rgba(0, 0, 0, 0.9);
            border: 1px solid #363a45;
            border-radius: 4px;
            color: #d1d4dc;
            font-size: 12px;
            pointer-events: none;
            z-index: 1000;
            display: none;
        }}
    </style>
</head>
<body>
    <div id="header">
        <div class="header-left">
            <div class="title">{title} <span class="current-tf" id="current-tf">{INTERVAL_TO_LABEL.get(default_interval, default_interval)}</span></div>
            <div class="timeframe-selector">
                {tf_buttons}
            </div>
            <div class="toolbar">
                <button class="tool-btn" id="btn-zoom-out" title="Zoom Out">-</button>
                <button class="tool-btn" id="btn-reset" title="Reset">R</button>
                <button class="tool-btn active" id="btn-crosshair" title="Crosshair">+</button>
                <button class="tool-btn active" id="btn-grid" title="Grid">G</button>
            </div>
            <div class="strategy-toolbar">
                {strategy_buttons}
            </div>
        </div>
        <div class="price-info" id="price-info">
            <span><span class="label">O:</span> <span class="value" id="open">-</span></span>
            <span><span class="label">H:</span> <span class="value" id="high">-</span></span>
            <span><span class="label">L:</span> <span class="value" id="low">-</span></span>
            <span><span class="label">C:</span> <span class="value" id="close">-</span></span>
            <span><span class="label">Vol:</span> <span class="value" id="volume">-</span></span>
            <span><span class="label">RSI:</span> <span class="value" id="rsi" style="color: #f7931a;">-</span></span>
            <span style="margin-left: 20px;"><span class="label">Refresh:</span> <span class="value" id="refresh-timer">{self.auto_refresh_seconds}s</span></span>
        </div>
    </div>
    <div id="chart-container"></div>
    <div id="signal-tooltip" class="signal-tooltip"></div>
    
    <script>
        const allData = {all_data_json};
        let currentInterval = '{default_interval}';
        
        const strategyConfig = {strategy_config_json};
        let enabledStrategies = new Set(
            Object.entries(strategyConfig)
                .filter(([name, config]) => config.enabled)
                .map(([name]) => name)
        );
        
        function getEnabledSignals(data) {{
            if (!data || !data.signals) return [];
            let signals = [];
            for (const [strategyName, strategySignals] of Object.entries(data.signals)) {{
                if (enabledStrategies.has(strategyName)) {{
                    signals = signals.concat(strategySignals);
                }}
            }}
            signals.sort((a, b) => a.time - b.time);
            return signals;
        }}
        
        const chartContainer = document.getElementById('chart-container');
        const chart = LightweightCharts.createChart(chartContainer, {{
            layout: {{ background: {{ type: 'solid', color: '#131722' }}, textColor: '#d1d4dc' }},
            grid: {{ vertLines: {{ color: '#1e222d' }}, horzLines: {{ color: '#1e222d' }} }},
            crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
            rightPriceScale: {{ borderColor: '#2a2e39', scaleMargins: {{ top: 0.02, bottom: 0.30 }} }},
            timeScale: {{
                borderColor: '#363a45',
                timeVisible: true,
                secondsVisible: false,
                tickMarkFormatter: (time) => {{
                    const date = new Date(time * 1000);
                    const day = date.getUTCDate();
                    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
                    const month = months[date.getUTCMonth()];
                    const hours = date.getUTCHours();
                    const mins = date.getUTCMinutes();
                    if (hours === 0 && mins === 0) return day + ' ' + month;
                    return day + ' ' + month + ' ' + hours.toString().padStart(2, '0') + ':' + mins.toString().padStart(2, '0');
                }},
            }},
        }});
        
        const candleSeries = chart.addCandlestickSeries({{
            upColor: '#26a69a', downColor: '#ef5350',
            borderUpColor: '#26a69a', borderDownColor: '#ef5350',
            wickUpColor: '#26a69a', wickDownColor: '#ef5350',
        }});
        
        const volumeSeries = chart.addHistogramSeries({{
            priceFormat: {{ type: 'volume' }},
            priceScaleId: 'volume',
        }});
        chart.priceScale('volume').applyOptions({{ scaleMargins: {{ top: 0.85, bottom: 0.05 }} }});
        
        const rsiSeries = chart.addLineSeries({{
            color: '#f7931a',
            lineWidth: 2,
            priceScaleId: 'rsi',
        }});
        chart.priceScale('rsi').applyOptions({{ scaleMargins: {{ top: 0.75, bottom: 0.15 }}, borderVisible: false }});
        
        const rsiUpperLine = chart.addLineSeries({{ color: '#2196f3', lineWidth: 1, lineStyle: 2, priceScaleId: 'rsi', crosshairMarkerVisible: false }});
        const rsiLowerLine = chart.addLineSeries({{ color: '#2196f3', lineWidth: 1, lineStyle: 2, priceScaleId: 'rsi', crosshairMarkerVisible: false }});
        
        function loadTimeframe(interval, skipFitContent = false) {{
            const data = allData[interval];
            if (!data || !data.candles || data.candles.length === 0) {{
                console.log('No data for interval:', interval);
                return;
            }}
            
            currentInterval = interval;
            
            candleSeries.setData(data.candles);
            candleSeries.setMarkers(getEnabledSignals(data));
            volumeSeries.setData(data.volume);
            
            if (data.rsi && data.rsi.length > 0) {{
                rsiSeries.setData(data.rsi);
                rsiUpperLine.setData(data.rsi.map(r => ({{ time: r.time, value: 70 }})));
                rsiLowerLine.setData(data.rsi.map(r => ({{ time: r.time, value: 30 }})));
            }}
            
            if (!skipFitContent) chart.timeScale().fitContent();
            
            // Update label
            const labels = {{'1minute': '1m', '30minute': '30m', 'day': '1D', 'week': '1W', 'month': '1M'}};
            document.getElementById('current-tf').textContent = labels[interval] || interval;
            
            if (data.candles.length > 0) {{
                const last = data.candles[data.candles.length - 1];
                const lastVol = data.volume[data.volume.length - 1];
                const lastRsi = data.rsi && data.rsi.length > 0 ? data.rsi[data.rsi.length - 1] : null;
                updatePriceInfo(last, lastVol, lastRsi);
            }}
        }}
        
        function updatePriceInfo(candle, vol, rsi) {{
            document.getElementById('open').textContent = candle.open.toFixed(2);
            document.getElementById('high').textContent = candle.high.toFixed(2);
            document.getElementById('low').textContent = candle.low.toFixed(2);
            document.getElementById('close').textContent = candle.close.toFixed(2);
            document.getElementById('volume').textContent = vol ? vol.value.toLocaleString() : '-';
            
            const rsiEl = document.getElementById('rsi');
            if (rsi && rsi.value) {{
                rsiEl.textContent = rsi.value.toFixed(1);
                rsiEl.style.color = rsi.value >= 70 ? '#ef5350' : rsi.value <= 30 ? '#26a69a' : '#f7931a';
            }}
            
            document.getElementById('close').className = candle.close >= candle.open ? 'value up' : 'value down';
        }}
        
        // Timeframe buttons
        document.querySelectorAll('.tf-btn').forEach(btn => {{
            btn.addEventListener('click', function() {{
                document.querySelectorAll('.tf-btn').forEach(b => b.classList.remove('active'));
                this.classList.add('active');
                loadTimeframe(this.dataset.interval);
            }});
        }});
        
        // Strategy buttons
        document.querySelectorAll('.strategy-btn').forEach(btn => {{
            btn.addEventListener('click', function() {{
                const strategy = this.dataset.strategy;
                if (enabledStrategies.has(strategy)) {{
                    enabledStrategies.delete(strategy);
                    this.classList.remove('active');
                }} else {{
                    enabledStrategies.add(strategy);
                    this.classList.add('active');
                }}
                sessionStorage.setItem('enabledStrategies', JSON.stringify([...enabledStrategies]));
                const data = allData[currentInterval];
                if (data) candleSeries.setMarkers(getEnabledSignals(data));
            }});
        }});
        
        // Tool buttons
        let crosshairEnabled = true, gridEnabled = true;
        
        document.getElementById('btn-zoom-out').addEventListener('click', () => {{
            const range = chart.timeScale().getVisibleRange();
            if (range) {{
                const span = range.to - range.from;
                chart.timeScale().setVisibleRange({{ from: range.from - span/2, to: range.to + span/2 }});
            }}
        }});
        
        document.getElementById('btn-reset').addEventListener('click', () => {{
            chart.timeScale().fitContent();
        }});
        
        document.getElementById('btn-crosshair').addEventListener('click', function() {{
            crosshairEnabled = !crosshairEnabled;
            chart.applyOptions({{ crosshair: {{ mode: crosshairEnabled ? 1 : 0 }} }});
            this.classList.toggle('active', crosshairEnabled);
        }});
        
        document.getElementById('btn-grid').addEventListener('click', function() {{
            gridEnabled = !gridEnabled;
            chart.applyOptions({{
                grid: {{
                    vertLines: {{ visible: gridEnabled }},
                    horzLines: {{ visible: gridEnabled }}
                }}
            }});
            this.classList.toggle('active', gridEnabled);
        }});
        
        // Crosshair move
        const signalTooltip = document.getElementById('signal-tooltip');
        chart.subscribeCrosshairMove((param) => {{
            if (param.time) {{
                const candle = param.seriesData.get(candleSeries);
                const vol = param.seriesData.get(volumeSeries);
                const rsi = param.seriesData.get(rsiSeries);
                if (candle) updatePriceInfo(candle, vol, rsi);
                
                const data = allData[currentInterval];
                if (data && data.signals) {{
                    for (const signals of Object.values(data.signals)) {{
                        const signal = signals.find(s => s.time === param.time);
                        if (signal && signal.tooltip && param.point) {{
                            signalTooltip.textContent = signal.tooltip;
                            signalTooltip.style.left = (param.point.x + 15) + 'px';
                            signalTooltip.style.top = (param.point.y - 30) + 'px';
                            signalTooltip.style.display = 'block';
                            return;
                        }}
                    }}
                }}
            }}
            signalTooltip.style.display = 'none';
        }});
        
        // Resize
        window.addEventListener('resize', () => {{
            chart.applyOptions({{ width: chartContainer.clientWidth, height: chartContainer.clientHeight }});
        }});
        chart.applyOptions({{ width: chartContainer.clientWidth, height: chartContainer.clientHeight }});
        
        // Restore state
        const savedTf = sessionStorage.getItem('lastTimeframe');
        const savedRange = sessionStorage.getItem('visibleRange');
        const savedStrategies = sessionStorage.getItem('enabledStrategies');
        
        if (savedStrategies) {{
            try {{
                enabledStrategies = new Set(JSON.parse(savedStrategies));
                document.querySelectorAll('.strategy-btn').forEach(btn => {{
                    btn.classList.toggle('active', enabledStrategies.has(btn.dataset.strategy));
                }});
            }} catch(e) {{}}
        }}
        
        if (savedTf && allData[savedTf]) {{
            loadTimeframe(savedTf, true);
            document.querySelectorAll('.tf-btn').forEach(b => {{
                b.classList.toggle('active', b.dataset.interval === savedTf);
            }});
            if (savedRange) {{
                setTimeout(() => {{
                    try {{ chart.timeScale().setVisibleRange(JSON.parse(savedRange)); }} catch(e) {{}}
                }}, 100);
            }}
        }} else {{
            loadTimeframe(currentInterval);
        }}
        
        // Auto-refresh
        const REFRESH_INTERVAL = {self.auto_refresh_seconds};
        if (REFRESH_INTERVAL > 0) {{
            let countdown = REFRESH_INTERVAL;
            const timer = document.getElementById('refresh-timer');
            
            setInterval(() => {{
                timer.textContent = countdown + 's';
                countdown--;
                if (countdown < 0) {{
                    sessionStorage.setItem('lastTimeframe', currentInterval);
                    const range = chart.timeScale().getVisibleRange();
                    if (range) sessionStorage.setItem('visibleRange', JSON.stringify(range));
                    location.reload();
                }}
            }}, 1000);
        }}
    </script>
</body>
</html>'''


# ==================== MAIN SYSTEM ====================
class LiveDataSystem:
    """Complete live data system"""
    
    def __init__(self):
        self.client = UpstoxClient()
        self.data_store = DataStore()
        self.instrument_key = config.DEFAULT_INSTRUMENT_KEY
        self.chart = None
        self.streamer = None
    
    def login(self) -> bool:
        return self.client.authenticate()
    
    def load_all_timeframes(self):
        """Load historical data for all timeframes"""
        today = datetime.now(IST)
        
        def load_interval(interval):
            days = INTERVAL_LIMITS.get(interval, 30)
            
            # Calculate proper date range
            to_date = today.strftime('%Y-%m-%d')
            from_date = (today - timedelta(days=days)).strftime('%Y-%m-%d')
            
            if interval == '1minute':
                # Use intraday API for 1-minute (today's data only)
                candles = self.client.get_intraday_candles(self.instrument_key, interval)
            else:
                candles = self.client.get_historical_candles(
                    self.instrument_key, interval, to_date, from_date
                )
            
            if candles:
                self.data_store.save_candles(self.instrument_key, interval, candles)
            
            return interval, len(candles) if candles else 0
        
        logger.info("Loading historical data...")
        
        with ThreadPoolExecutor(max_workers=5) as executor:
            results = list(executor.map(load_interval, INTERVAL_MAP.values()))
        
        for interval, count in results:
            label = INTERVAL_TO_LABEL.get(interval, interval)
            logger.info(f"  {label}: {count} candles")
    
    def generate_chart(self, title: str = None):
        """Generate chart HTML"""
        if title is None:
            title = self.instrument_key.split('|')[-1]
        
        self.chart = LiveChart(self.data_store, self.instrument_key)
        self.chart.load_all_timeframes()
        self.chart.save_html("chart.html", title)
        
        return self.chart.all_data
    
    def start_live_feed(self):
        """Start WebSocket live feed"""
        if not is_market_open():
            logger.info("Market closed - live feed not started")
            return
        
        self.streamer = LiveDataStreamer(self.client, self.instrument_key)
        
        def on_tick(tick):
            logger.debug(f"Tick: {tick['ltp']:.2f}")
        
        self.streamer.add_callback(on_tick)
        self.streamer.start()
    
    def stop(self):
        if self.streamer:
            self.streamer.stop()
        self.data_store.close()


# ==================== WEB SERVER ====================
def start_web_server(port: int = 8080):
    """Start web server to serve chart"""
    from http.server import SimpleHTTPRequestHandler
    import functools
    
    directory = os.path.dirname(__file__)
    handler = functools.partial(SimpleHTTPRequestHandler, directory=directory)
    
    server = HTTPServer(('0.0.0.0', port), handler)
    logger.info(f"")
    logger.info(f"========================================")
    logger.info(f"  CHART: http://localhost:{port}/chart.html")
    logger.info(f"========================================")
    logger.info(f"")
    server.serve_forever()


# ==================== MARKET HOURS ====================
def is_market_open() -> bool:
    now = datetime.now(IST)
    
    if now.weekday() >= 5:
        return False
    
    market_open = now.replace(hour=config.MARKET_OPEN_HOUR, minute=config.MARKET_OPEN_MINUTE, second=0, microsecond=0)
    market_close = now.replace(hour=config.MARKET_CLOSE_HOUR, minute=config.MARKET_CLOSE_MINUTE, second=0, microsecond=0)
    
    return market_open <= now <= market_close


# ==================== MAIN ====================
def main():
    print("""
    ===========================================================
         UPSTOX LIVE TRADING & CHART SYSTEM (Full Featured)
    ===========================================================
    
    Features:
    - Historical candle data (1m, 30m, Day, Week, Month)
    - Real-time WebSocket streaming
    - TradingView-style interactive charts
    - Technical indicators (RSI, EMA)
    - Trading strategies with buy/sell signals
    - Telegram notifications
    - Symbol selection
    - Auto-refresh with state preservation
    
    ===========================================================
    """)
    
    # Configure Telegram
    if config.TELEGRAM_ENABLED:
        TelegramNotifier.configure(config.TELEGRAM_BOT_TOKEN, config.TELEGRAM_CHAT_IDS)
        TelegramNotifier.test_connection()
    
    # Initialize system
    system = LiveDataSystem()
    
    try:
        # Login
        if not system.login():
            logger.error("Authentication failed!")
            return
        
        # Load historical data
        system.load_all_timeframes()
        
        # Generate chart
        all_data = system.generate_chart()
        
        # Mark existing signals
        symbol_name = system.instrument_key.split('|')[-1]
        NotificationManager.mark_existing_signals({k: v for k, v in system.chart.all_data.items()}, symbol_name)
        NotificationManager.enable_live_mode()
        
        # Start web server in background
        web_thread = threading.Thread(target=start_web_server, args=(config.WEB_SERVER_PORT,), daemon=True)
        web_thread.start()
        
        # Start live feed if market open
        system.start_live_feed()
        
        # Main loop
        logger.info("System running. Press Ctrl+C to stop.")
        
        while True:
            time.sleep(30)
            
            # Refresh chart
            if is_market_open():
                # Refresh intraday data
                candles = system.client.get_intraday_candles(system.instrument_key, '1minute')
                if candles:
                    system.data_store.save_candles(system.instrument_key, '1minute', candles)
                
                system.generate_chart()
                
                # Check for new signals
                NotificationManager.notify_new_signals(system.chart.all_data, symbol_name)
            else:
                system.generate_chart()
                
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        system.stop()


if __name__ == '__main__':
    main()
