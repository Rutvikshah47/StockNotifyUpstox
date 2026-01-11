#!/usr/bin/env python3
"""
Upstox Professional Trading Platform - Backend API Server
=========================================================

A comprehensive trading platform utilizing ALL Upstox APIs:
- User Management (profile, funds, margins)
- Portfolio Management (holdings, positions, P&L)
- Order Management (place, modify, cancel, GTT, multi-orders)
- Market Data (quotes, historical, real-time WebSocket)
- Options (chains, contracts, Greeks)
- Market Info (holidays, timings, status)
- Charges (brokerage, margins)

Uses LOCAL SDK from sdk-reference/ instead of pip installed package.
"""

import os
import sys
import json
import time
import sqlite3
import threading
import webbrowser
from datetime import datetime, timedelta
from functools import lru_cache, wraps
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs, quote
import urllib.request

# Prioritize local SDK
SDK_PATH = os.path.join(os.path.dirname(__file__), 'sdk-reference')
sys.path.insert(0, SDK_PATH)

# Flask
from flask import Flask, jsonify, request, send_from_directory, redirect
from flask_cors import CORS
from flask_socketio import SocketIO, emit

# Timezone
import pytz

# Logging
from logzero import logger, logfile

# Data processing
import pandas as pd
import numpy as np

# NOW import Upstox from local SDK
import upstox_client
from upstox_client.rest import ApiException
from upstox_client import (
    Configuration, ApiClient,
    LoginApi, UserApi, PortfolioApi, OrderApi, OrderApiV3,
    HistoryApi, HistoryV3Api, MarketQuoteApi, OptionsApi, ChargeApi,
    MarketHolidaysAndTimingsApi, TradeProfitAndLossApi, WebsocketApi,
    MarketDataStreamerV3, PortfolioDataStreamer
)

# Local config
import config

# ==================== CONSTANTS ====================
IST = pytz.timezone('Asia/Kolkata')
API_VERSION = "2.0"


def is_market_open() -> bool:
    """Check if Indian stock market is currently open"""
    now = datetime.now(IST)
    
    # Weekend check
    if now.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    
    # Market hours: 9:15 AM to 3:30 PM IST
    market_open = now.replace(
        hour=config.MARKET_OPEN_HOUR, 
        minute=config.MARKET_OPEN_MINUTE, 
        second=0, 
        microsecond=0
    )
    market_close = now.replace(
        hour=config.MARKET_CLOSE_HOUR, 
        minute=config.MARKET_CLOSE_MINUTE, 
        second=0, 
        microsecond=0
    )
    
    return market_open <= now <= market_close

# ==================== LOGGING ====================
log_dir = os.path.join(os.path.dirname(__file__), 'logs', datetime.now().strftime('%Y-%m-%d'))
os.makedirs(log_dir, exist_ok=True)
logfile(os.path.join(log_dir, 'app.log'), maxBytes=10*1024*1024, backupCount=3)

# ==================== FLASK APP ====================
app = Flask(__name__, static_folder='frontend/dist', static_url_path='')
CORS(app, resources={r"/api/*": {"origins": "*"}})
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')


# ==================== TOKEN STORAGE ====================
class TokenStore:
    """Persist access token to file with daily expiry"""
    
    TOKEN_FILE = os.path.join(os.path.dirname(__file__), 'access_token.json')
    
    @classmethod
    def save(cls, access_token: str, token_type: str = "Bearer"):
        data = {
            'access_token': access_token,
            'token_type': token_type,
            'saved_at': datetime.now(IST).isoformat(),
        }
        with open(cls.TOKEN_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        logger.info("Access token saved")
    
    @classmethod
    def load(cls) -> dict:
        if not os.path.exists(cls.TOKEN_FILE):
            return None
        
        try:
            with open(cls.TOKEN_FILE, 'r') as f:
                data = json.load(f)
            
            saved_at = datetime.fromisoformat(data['saved_at'])
            now = datetime.now(IST)
            
            if saved_at.date() == now.date():
                logger.info("Using cached access token")
                return data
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


# ==================== NOTIFICATION MANAGER ====================
class NotificationManager:
    """Send notifications to Telegram for trading signals"""
    
    _sent_signals = set()  # Track sent signals to avoid duplicates
    
    @classmethod
    def test_connection(cls) -> bool:
        """Test Telegram connection on startup"""
        if not config.TELEGRAM_ENABLED:
            logger.info("Telegram notifications disabled")
            return False
        
        if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_IDS:
            logger.warning("Telegram not configured - missing bot token or chat IDs")
            return False
        
        test_msg = "🔔 <b>StockNotify Connected!</b>\n\n✅ Upstox alerts are working\n📊 Ready to send trading signals"
        result = cls.send_telegram(test_msg)
        
        if result:
            logger.info("✅ Telegram test message sent successfully!")
        else:
            logger.error("❌ Failed to send Telegram test message")
        
        return result
    
    @classmethod
    def send_telegram(cls, message: str) -> bool:
        """Send message to all configured Telegram chat IDs"""
        if not config.TELEGRAM_ENABLED:
            return False
        
        if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_IDS:
            logger.warning("Telegram not configured properly")
            return False
        
        success = False
        for chat_id in config.TELEGRAM_CHAT_IDS:
            try:
                encoded_msg = quote(message)
                url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage?chat_id={chat_id}&text={encoded_msg}&parse_mode=HTML"
                
                req = urllib.request.Request(url, method='GET')
                req.add_header('User-Agent', 'TradingPlatform/1.0')
                
                with urllib.request.urlopen(req, timeout=10) as response:
                    if response.status == 200:
                        logger.info(f"Telegram sent to {chat_id}")
                        success = True
                    else:
                        logger.error(f"Telegram failed: {response.status}")
            except Exception as e:
                logger.error(f"Telegram error for {chat_id}: {e}")
        
        return success
    
    @classmethod
    def notify_signal(cls, signal: dict, instrument: str, is_live: bool = False) -> bool:
        """
        Send notification for a trading signal.
        Only sends for live signals to avoid flooding with historical data.
        """
        if not is_live:
            return False  # Don't notify for historical signals
        
        # Create unique signal identifier
        signal_id = f"{signal.get('time')}_{signal.get('type')}_{signal.get('strategy')}_{instrument}"
        
        # Check if already sent
        if signal_id in cls._sent_signals:
            return False
        
        cls._sent_signals.add(signal_id)
        
        # Keep only last 1000 signals in memory
        if len(cls._sent_signals) > 1000:
            cls._sent_signals = set(list(cls._sent_signals)[-500:])
        
        # Format message
        signal_type = signal.get('type', 'SIGNAL')
        strategy = signal.get('strategy', 'Unknown').replace('_', ' ')
        price = signal.get('price', 0)
        label = signal.get('label', '')
        
        emoji = '🟢' if signal_type == 'BUY' else '🔴'
        
        message = f"""
{emoji} <b>{signal_type} SIGNAL</b> {emoji}

📊 <b>Instrument:</b> {instrument}
💰 <b>Price:</b> ₹{price:.2f}
📈 <b>Strategy:</b> {strategy}

📝 {label}

⏰ {datetime.now(IST).strftime('%H:%M:%S')} IST
        """.strip()
        
        return cls.send_telegram(message)


# ==================== WATCHLIST SCANNER ====================
class WatchlistScanner:
    """
    Background scanner that monitors all watchlist instruments for trading signals.
    Runs periodically and sends notifications based on per-instrument settings.
    """
    
    _instance = None
    _running = False
    _thread = None
    _scan_interval = 60  # Scan every 60 seconds
    _recent_signals = []  # Store recent signals for dashboard
    
    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def start(self):
        """Start the background scanner"""
        if WatchlistScanner._running:
            logger.info("Watchlist scanner already running")
            return
        
        WatchlistScanner._running = True
        WatchlistScanner._thread = threading.Thread(target=self._scan_loop, daemon=True)
        WatchlistScanner._thread.start()
        logger.info("📡 Watchlist signal scanner started")
    
    def stop(self):
        """Stop the background scanner"""
        WatchlistScanner._running = False
        logger.info("Watchlist scanner stopped")
    
    def _scan_loop(self):
        """Main scanning loop"""
        while WatchlistScanner._running:
            try:
                if is_market_open():
                    self._scan_all_instruments()
                else:
                    logger.debug("Market closed - scanner paused")
            except Exception as e:
                logger.error(f"Scanner error: {e}")
            
            time.sleep(WatchlistScanner._scan_interval)
    
    def _scan_all_instruments(self):
        """Scan all watchlist instruments for signals"""
        try:
            # Get watchlist with settings
            watchlist = db.get_watchlist()
            if not watchlist:
                return
            
            logger.debug(f"Scanning {len(watchlist)} watchlist instruments...")
            
            for item in watchlist:
                try:
                    self._scan_instrument(item)
                except Exception as e:
                    logger.error(f"Error scanning {item.get('name', item['instrument_key'])}: {e}")
                
                # Small delay between instruments to avoid rate limiting
                time.sleep(0.5)
                
        except Exception as e:
            logger.error(f"Watchlist scan error: {e}")
    
    def _scan_instrument(self, item: dict):
        """Scan a single instrument for signals"""
        instrument_key = item['instrument_key']
        name = item.get('name', instrument_key.split('|')[-1])
        
        # Get settings for this instrument
        settings = db.get_watchlist_settings(instrument_key)
        if not settings:
            # Create default settings if not exists
            db.update_watchlist_settings(instrument_key)
            settings = db.get_watchlist_settings(instrument_key)
        
        if not settings.get('notifications_enabled', True):
            return  # Notifications disabled for this instrument
        
        enabled_strategies = settings.get('strategies', ['rsi_cross_30', 'range_breakout'])
        interval = settings.get('interval', '5minute')
        
        if not enabled_strategies:
            return  # No strategies enabled
        
        # Fetch recent candles for this instrument
        try:
            candles = api.get_intraday_candles(instrument_key, interval)
            if not candles or len(candles) < 20:
                return
            
            # Convert to DataFrame and calculate indicators
            df = pd.DataFrame(candles)
            if len(df.columns) >= 7:
                df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume', 'oi']
            else:
                df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            df = df.sort_values('timestamp').reset_index(drop=True)
            
            # Add unix_time column for consistency with calculate_indicators
            df['unix_time'] = pd.to_datetime(df['timestamp']).apply(lambda x: int(x.timestamp()) if hasattr(x, 'timestamp') else 0)
            
            # Calculate all indicators including RSI
            df = calculate_indicators(df)
            
            # Generate signals
            signals = generate_signals(df, interval)
            
            # Filter signals by enabled strategies
            filtered_signals = [s for s in signals if s.get('strategy') in enabled_strategies]
            
            if not filtered_signals:
                return
            
            # Get the latest signal
            latest_signal = filtered_signals[-1]
            signal_time = latest_signal.get('time')
            signal_type = latest_signal.get('type')
            
            # Check if this is a new signal (not already notified)
            last_signal_time = settings.get('last_signal_time')
            
            if str(signal_time) != str(last_signal_time):
                # New signal! Send notification
                logger.info(f"🔔 New {signal_type} signal for {name} via {latest_signal.get('strategy')}")
                
                # Update last signal
                db.update_last_signal(instrument_key, str(signal_time), signal_type)
                
                # Add to recent signals
                self._add_recent_signal({
                    **latest_signal,
                    'instrument_key': instrument_key,
                    'name': name,
                    'notified_at': datetime.now(IST).isoformat()
                })
                
                # Send notification
                NotificationManager.notify_signal(latest_signal, name, is_live=True)
                
        except Exception as e:
            logger.error(f"Error fetching data for {name}: {e}")
    
    def _add_recent_signal(self, signal: dict):
        """Add signal to recent signals list"""
        WatchlistScanner._recent_signals.insert(0, signal)
        # Keep only last 50 signals
        WatchlistScanner._recent_signals = WatchlistScanner._recent_signals[:50]
    
    @classmethod
    def get_recent_signals(cls) -> list:
        """Get recent signals for dashboard"""
        return cls._recent_signals.copy()
    
    @classmethod
    def clear_recent_signals(cls):
        """Clear recent signals"""
        cls._recent_signals = []


# Global scanner instance
watchlist_scanner = None


# ==================== DATABASE ====================
class Database:
    """SQLite database for market data and orders"""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.join(os.path.dirname(__file__), 'trading.db')
        self.db_path = db_path
        self.lock = threading.Lock()
        self._init_db()
    
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Candles table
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
        
        # Index
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_candles_lookup 
            ON candles(instrument_key, interval, timestamp)
        ''')
        
        # Watchlist table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_key TEXT UNIQUE NOT NULL,
                name TEXT,
                exchange TEXT,
                added_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Watchlist settings table (notification toggles, strategies)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS watchlist_settings (
                instrument_key TEXT PRIMARY KEY,
                notifications_enabled INTEGER DEFAULT 1,
                strategies TEXT DEFAULT '["rsi_cross_30","range_breakout"]',
                interval TEXT DEFAULT '5minute',
                last_signal_time TEXT,
                last_signal_type TEXT
            )
        ''')
        
        # Alerts table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_key TEXT NOT NULL,
                condition TEXT NOT NULL,
                target_price REAL,
                triggered INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                triggered_at TEXT
            )
        ''')
        
        # Signals table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_key TEXT NOT NULL,
                interval TEXT NOT NULL,
                signal_type TEXT NOT NULL,
                strategy TEXT NOT NULL,
                price REAL NOT NULL,
                timestamp TEXT NOT NULL,
                notified INTEGER DEFAULT 0
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("Database initialized")
    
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
    
    def get_watchlist(self) -> list:
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM watchlist ORDER BY added_at DESC')
            rows = cursor.fetchall()
            conn.close()
            return [{'id': r[0], 'instrument_key': r[1], 'name': r[2], 'exchange': r[3], 'added_at': r[4]} for r in rows]
    
    def add_to_watchlist(self, instrument_key: str, name: str, exchange: str):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('INSERT OR REPLACE INTO watchlist (instrument_key, name, exchange) VALUES (?, ?, ?)',
                         (instrument_key, name, exchange))
            conn.commit()
            conn.close()
    
    def remove_from_watchlist(self, instrument_key: str):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('DELETE FROM watchlist WHERE instrument_key = ?', (instrument_key,))
            cursor.execute('DELETE FROM watchlist_settings WHERE instrument_key = ?', (instrument_key,))
            conn.commit()
            conn.close()
    
    def get_watchlist_settings(self, instrument_key: str = None) -> dict | list:
        """Get settings for one or all watchlist instruments"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if instrument_key:
                cursor.execute('SELECT * FROM watchlist_settings WHERE instrument_key = ?', (instrument_key,))
                row = cursor.fetchone()
                conn.close()
                if row:
                    return {
                        'instrument_key': row[0],
                        'notifications_enabled': bool(row[1]),
                        'strategies': json.loads(row[2]) if row[2] else [],
                        'interval': row[3] or '5minute',
                        'last_signal_time': row[4],
                        'last_signal_type': row[5]
                    }
                return None
            else:
                cursor.execute('SELECT * FROM watchlist_settings')
                rows = cursor.fetchall()
                conn.close()
                return [{
                    'instrument_key': r[0],
                    'notifications_enabled': bool(r[1]),
                    'strategies': json.loads(r[2]) if r[2] else [],
                    'interval': r[3] or '5minute',
                    'last_signal_time': r[4],
                    'last_signal_type': r[5]
                } for r in rows]
    
    def update_watchlist_settings(self, instrument_key: str, notifications_enabled: bool = None, 
                                   strategies: list = None, interval: str = None):
        """Update settings for a watchlist instrument"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get current settings or create default
            cursor.execute('SELECT * FROM watchlist_settings WHERE instrument_key = ?', (instrument_key,))
            existing = cursor.fetchone()
            
            if existing:
                updates = []
                params = []
                if notifications_enabled is not None:
                    updates.append('notifications_enabled = ?')
                    params.append(1 if notifications_enabled else 0)
                if strategies is not None:
                    updates.append('strategies = ?')
                    params.append(json.dumps(strategies))
                if interval is not None:
                    updates.append('interval = ?')
                    params.append(interval)
                
                if updates:
                    params.append(instrument_key)
                    cursor.execute(f'UPDATE watchlist_settings SET {", ".join(updates)} WHERE instrument_key = ?', params)
            else:
                cursor.execute('''
                    INSERT INTO watchlist_settings (instrument_key, notifications_enabled, strategies, interval)
                    VALUES (?, ?, ?, ?)
                ''', (
                    instrument_key,
                    1 if notifications_enabled is None or notifications_enabled else 0,
                    json.dumps(strategies) if strategies else '["rsi_cross_30","range_breakout"]',
                    interval or '5minute'
                ))
            
            conn.commit()
            conn.close()
    
    def update_last_signal(self, instrument_key: str, signal_time: str, signal_type: str):
        """Update last signal info for a watchlist instrument"""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO watchlist_settings (instrument_key, last_signal_time, last_signal_type)
                VALUES (?, ?, ?)
                ON CONFLICT(instrument_key) DO UPDATE SET 
                    last_signal_time = excluded.last_signal_time,
                    last_signal_type = excluded.last_signal_type
            ''', (instrument_key, signal_time, signal_type))
            conn.commit()
            conn.close()


# Global database instance
db = Database()


# ==================== UPSTOX API CLIENT ====================
class UpstoxAPI:
    """Comprehensive Upstox API wrapper using LOCAL SDK"""
    
    def __init__(self):
        self.configuration = Configuration()
        self.access_token = None
        self.api_client = None
        self._user_info = None
        
        # Lazy-loaded API instances
        self._apis = {}
    
    def _get_api(self, api_class):
        """Lazy load API instances"""
        name = api_class.__name__
        if name not in self._apis:
            self._apis[name] = api_class(self.api_client)
        return self._apis[name]
    
    @property
    def user_api(self): return self._get_api(UserApi)
    @property
    def portfolio_api(self): return self._get_api(PortfolioApi)
    @property
    def order_api(self): return self._get_api(OrderApi)
    @property
    def order_api_v3(self): return self._get_api(OrderApiV3)
    @property
    def history_api(self): return self._get_api(HistoryApi)
    @property
    def history_v3_api(self): return self._get_api(HistoryV3Api)
    @property
    def quote_api(self): return self._get_api(MarketQuoteApi)
    @property
    def options_api(self): return self._get_api(OptionsApi)
    @property
    def charge_api(self): return self._get_api(ChargeApi)
    @property
    def market_api(self): return self._get_api(MarketHolidaysAndTimingsApi)
    @property
    def pnl_api(self): return self._get_api(TradeProfitAndLossApi)
    @property
    def websocket_api(self): return self._get_api(WebsocketApi)
    
    def is_authenticated(self) -> bool:
        return self.access_token is not None
    
    def authenticate(self, auth_code: str = None) -> dict:
        """Authenticate using cached token or auth code"""
        
        # Try cached token
        cached = TokenStore.load()
        if cached:
            self.access_token = cached['access_token']
            self._setup_client()
            if self._verify_token():
                return {'success': True, 'message': 'Authenticated with cached token'}
            TokenStore.clear()
        
        # Need auth code
        if not auth_code:
            auth_url = self.get_auth_url()
            return {'success': False, 'auth_url': auth_url, 'message': 'Authentication required'}
        
        # Exchange code for token
        try:
            login_api = LoginApi()
            response = login_api.token(
                api_version=API_VERSION,
                code=auth_code,
                client_id=config.API_KEY,
                client_secret=config.API_SECRET,
                redirect_uri=config.REDIRECT_URI,
                grant_type="authorization_code"
            )
            
            self.access_token = response.access_token
            TokenStore.save(self.access_token)
            self._setup_client()
            
            logger.info("Authentication successful!")
            return {'success': True, 'message': 'Authenticated successfully'}
            
        except ApiException as e:
            logger.error(f"Authentication failed: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_auth_url(self) -> str:
        return (
            f"https://api.upstox.com/v2/login/authorization/dialog"
            f"?response_type=code&client_id={config.API_KEY}"
            f"&redirect_uri={quote(config.REDIRECT_URI)}"
        )
    
    def _setup_client(self):
        self.configuration.access_token = self.access_token
        self.api_client = ApiClient(self.configuration)
        self._apis.clear()
    
    def _verify_token(self) -> bool:
        try:
            profile = self.user_api.get_profile(API_VERSION)
            self._user_info = {
                'user_id': profile.data.user_id,
                'user_name': profile.data.user_name,
                'email': profile.data.email,
                'broker': profile.data.broker,
                'exchanges': profile.data.exchanges,
                'products': profile.data.products,
                'order_types': profile.data.order_types,
                'poa': profile.data.poa
            }
            logger.info(f"Logged in as: {self._user_info['user_name']} ({self._user_info['user_id']})")
            return True
        except Exception as e:
            logger.error(f"Token verification failed: {e}")
            return False
    
    # ==================== USER APIs ====================
    def get_profile(self) -> dict:
        try:
            response = self.user_api.get_profile(API_VERSION)
            data = response.data
            return {
                'user_id': data.user_id,
                'user_name': data.user_name,
                'email': data.email,
                'broker': data.broker,
                'exchanges': data.exchanges,
                'products': data.products,
                'order_types': data.order_types,
                'poa': data.poa
            }
        except ApiException as e:
            logger.error(f"Get profile error: {e}")
            return None
    
    def _to_dict(self, obj):
        """Convert SDK object to dict recursively"""
        if obj is None:
            return None
        if isinstance(obj, (str, int, float, bool)):
            return obj
        if isinstance(obj, list):
            return [self._to_dict(item) for item in obj]
        if isinstance(obj, dict):
            return {k: self._to_dict(v) for k, v in obj.items()}
        # Handle SDK objects with to_dict method
        if hasattr(obj, 'to_dict'):
            return obj.to_dict()
        # Handle objects with __dict__
        if hasattr(obj, '__dict__'):
            return {k: self._to_dict(v) for k, v in obj.__dict__.items() if not k.startswith('_')}
        return str(obj)
    
    def get_funds(self, segment: str = None) -> dict:
        try:
            if segment:
                response = self.user_api.get_user_fund_margin(API_VERSION, segment=segment)
            else:
                response = self.user_api.get_user_fund_margin(API_VERSION)
            
            if response.status == 'success' and response.data:
                # Use to_dict if available, otherwise convert manually
                return self._to_dict(response.data)
            return {}
        except ApiException as e:
            logger.error(f"Get funds error: {e}")
            return {}
    
    # ==================== PORTFOLIO APIs ====================
    def get_holdings(self) -> list:
        try:
            response = self.portfolio_api.get_holdings(API_VERSION)
            if response.status == 'success' and response.data:
                return [self._format_holding(h) for h in response.data]
            return []
        except ApiException as e:
            logger.error(f"Get holdings error: {e}")
            return []
    
    def _format_holding(self, h) -> dict:
        return {
            'isin': h.isin,
            'instrument_token': h.instrument_token,
            'trading_symbol': h.trading_symbol,
            'company_name': h.company_name,
            'quantity': h.quantity,
            'average_price': h.average_price,
            'last_price': h.last_price,
            'close_price': h.close_price,
            'pnl': h.pnl,
            'day_change': h.day_change,
            'day_change_percentage': h.day_change_percentage,
            't1_quantity': h.t1_quantity,
        }
    
    def get_positions(self) -> list:
        try:
            response = self.portfolio_api.get_positions(API_VERSION)
            if response.status == 'success' and response.data:
                return [self._format_position(p) for p in response.data]
            return []
        except ApiException as e:
            logger.error(f"Get positions error: {e}")
            return []
    
    def _format_position(self, p) -> dict:
        return {
            'instrument_token': p.instrument_token,
            'trading_symbol': p.trading_symbol,
            'exchange': p.exchange,
            'product': p.product,
            'quantity': p.quantity,
            'overnight_quantity': p.overnight_quantity,
            'multiplier': p.multiplier,
            'average_price': p.average_price,
            'close_price': p.close_price,
            'last_price': p.last_price,
            'value': p.value,
            'pnl': p.pnl,
            'unrealised': p.unrealised,
            'realised': p.realised,
            'buy_quantity': p.buy_quantity,
            'buy_price': p.buy_price,
            'buy_value': p.buy_value,
            'sell_quantity': p.sell_quantity,
            'sell_price': p.sell_price,
            'sell_value': p.sell_value,
        }
    
    def convert_position(self, instrument_key: str, old_product: str, 
                        new_product: str, transaction_type: str, quantity: int) -> dict:
        try:
            request = upstox_client.ConvertPositionRequest(
                instrument_token=instrument_key,
                new_product=new_product,
                old_product=old_product,
                transaction_type=transaction_type,
                quantity=quantity
            )
            response = self.portfolio_api.convert_positions(request, API_VERSION)
            return {'success': True, 'data': response.data}
        except ApiException as e:
            logger.error(f"Convert position error: {e}")
            return {'success': False, 'error': str(e)}
    
    # ==================== ORDER APIs ====================
    def place_order(self, instrument_key: str, quantity: int, side: str,
                   order_type: str = 'MARKET', price: float = 0,
                   trigger_price: float = 0, product: str = 'I',
                   validity: str = 'DAY', disclosed_quantity: int = 0,
                   is_amo: bool = False, tag: str = None) -> dict:
        try:
            request = upstox_client.PlaceOrderRequest(
                quantity=quantity,
                product=product,
                validity=validity,
                price=price,
                tag=tag or '',
                instrument_token=instrument_key,
                order_type=order_type,
                transaction_type=side,
                disclosed_quantity=disclosed_quantity,
                trigger_price=trigger_price,
                is_amo=is_amo
            )
            
            response = self.order_api.place_order(request, API_VERSION)
            logger.info(f"Order placed: {response.data.order_id if response.data else 'N/A'}")
            return {
                'success': True,
                'order_id': response.data.order_id if response.data else None,
                'message': response.status
            }
        except ApiException as e:
            logger.error(f"Place order error: {e}")
            return {'success': False, 'error': str(e)}
    
    def modify_order(self, order_id: str, quantity: int = None, price: float = None,
                    order_type: str = None, trigger_price: float = None,
                    validity: str = None, disclosed_quantity: int = None) -> dict:
        try:
            request = upstox_client.ModifyOrderRequest(
                order_id=order_id,
                quantity=quantity,
                price=price,
                order_type=order_type,
                trigger_price=trigger_price,
                validity=validity,
                disclosed_quantity=disclosed_quantity
            )
            
            response = self.order_api.modify_order(request, API_VERSION)
            return {'success': True, 'order_id': order_id}
        except ApiException as e:
            logger.error(f"Modify order error: {e}")
            return {'success': False, 'error': str(e)}
    
    def cancel_order(self, order_id: str) -> dict:
        try:
            response = self.order_api.cancel_order(order_id, API_VERSION)
            return {'success': True, 'order_id': order_id}
        except ApiException as e:
            logger.error(f"Cancel order error: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_order_book(self) -> list:
        try:
            response = self.order_api.get_order_book(API_VERSION)
            if response.status == 'success' and response.data:
                return [self._format_order(o) for o in response.data]
            return []
        except ApiException as e:
            logger.error(f"Order book error: {e}")
            return []
    
    def _format_order(self, o) -> dict:
        return {
            'order_id': o.order_id,
            'exchange_order_id': o.exchange_order_id,
            'instrument_token': o.instrument_token,
            'trading_symbol': o.trading_symbol,
            'exchange': o.exchange,
            'order_type': o.order_type,
            'transaction_type': o.transaction_type,
            'product': o.product,
            'validity': o.validity,
            'quantity': o.quantity,
            'disclosed_quantity': o.disclosed_quantity,
            'price': o.price,
            'trigger_price': o.trigger_price,
            'average_price': o.average_price,
            'filled_quantity': o.filled_quantity,
            'pending_quantity': o.pending_quantity,
            'status': o.status,
            'is_amo': o.is_amo,
            'order_request_id': o.order_request_id,
            'order_timestamp': str(o.order_timestamp) if o.order_timestamp else None,
            'exchange_timestamp': str(o.exchange_timestamp) if o.exchange_timestamp else None,
        }
    
    def get_order_history(self, order_id: str = None, tag: str = None) -> list:
        try:
            response = self.order_api.get_order_details(API_VERSION, order_id=order_id, tag=tag)
            if response.status == 'success' and response.data:
                return [self._format_order(o) for o in response.data]
            return []
        except ApiException as e:
            logger.error(f"Order history error: {e}")
            return []
    
    def get_trades(self) -> list:
        try:
            response = self.order_api.get_trade_history(API_VERSION)
            if response.status == 'success' and response.data:
                return [self._format_trade(t) for t in response.data]
            return []
        except ApiException as e:
            logger.error(f"Trades error: {e}")
            return []
    
    def _format_trade(self, t) -> dict:
        return {
            'exchange': t.exchange,
            'product': t.product,
            'trading_symbol': t.trading_symbol,
            'instrument_token': t.instrument_token,
            'order_type': t.order_type,
            'transaction_type': t.transaction_type,
            'quantity': t.quantity,
            'exchange_order_id': t.exchange_order_id,
            'order_id': t.order_id,
            'exchange_time': str(t.exchange_time) if t.exchange_time else None,
            'average_price': t.average_price,
            'trade_id': t.trade_id,
            'order_ref_id': t.order_ref_id,
        }
    
    def exit_all_positions(self, segment: str = None) -> dict:
        try:
            response = self.order_api.exit_positions(segment=segment)
            return {'success': True, 'data': response.data}
        except ApiException as e:
            logger.error(f"Exit positions error: {e}")
            return {'success': False, 'error': str(e)}
    
    # ==================== GTT ORDERS ====================
    def place_gtt_order(self, instrument_key: str, trigger_price: float,
                       transaction_type: str, quantity: int, price: float = None,
                       order_type: str = 'LIMIT', product: str = 'D') -> dict:
        try:
            request = upstox_client.GttPlaceOrderRequest(
                type='single',
                instrument_token=instrument_key,
                transaction_type=transaction_type,
                quantity=quantity,
                price=price,
                trigger_price=trigger_price,
                order_type=order_type,
                product=product
            )
            response = self.order_api_v3.place_gtt_order(request)
            return {'success': True, 'gtt_order_id': response.data.gtt_order_id if response.data else None}
        except ApiException as e:
            logger.error(f"Place GTT order error: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_gtt_orders(self, gtt_order_id: str = None) -> list:
        try:
            response = self.order_api_v3.get_gtt_order_details(gtt_order_id=gtt_order_id)
            if response.status == 'success' and response.data:
                data = response.data if isinstance(response.data, list) else [response.data]
                return [self._to_dict(item) for item in data]
            return []
        except ApiException as e:
            logger.error(f"Get GTT orders error: {e}")
            return []
    
    def cancel_gtt_order(self, gtt_order_id: str) -> dict:
        try:
            request = upstox_client.GttCancelOrderRequest(gtt_order_id=gtt_order_id)
            response = self.order_api_v3.cancel_gtt_order(request)
            return {'success': True}
        except ApiException as e:
            logger.error(f"Cancel GTT order error: {e}")
            return {'success': False, 'error': str(e)}
    
    # ==================== MARKET DATA APIs ====================
    def get_quotes(self, symbols: list) -> dict:
        try:
            symbol_str = ','.join(symbols)
            response = self.quote_api.get_full_market_quote(symbol_str, API_VERSION)
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return {}
        except ApiException as e:
            logger.error(f"Get quotes error: {e}")
            return {}
    
    def get_ltp(self, symbols: list) -> dict:
        try:
            symbol_str = ','.join(symbols)
            response = self.quote_api.ltp(symbol_str, API_VERSION)
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return {}
        except ApiException as e:
            logger.error(f"Get LTP error: {e}")
            return {}
    
    def get_ohlc(self, symbols: list, interval: str = '1d') -> dict:
        try:
            symbol_str = ','.join(symbols)
            response = self.quote_api.get_market_quote_ohlc(symbol_str, interval, API_VERSION)
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return {}
        except ApiException as e:
            logger.error(f"Get OHLC error: {e}")
            return {}
    
    def _parse_interval_v3(self, interval: str) -> tuple:
        """
        Convert interval string to V3 API format (unit, interval).
        V3 API Reference: https://upstox.com/developer/api-documentation/v3/get-historical-candle-data
        
        Supported formats:
        - '1minute', '5minute', '15minute', '30minute' -> ('minutes', '1'), ('minutes', '5'), etc.
        - '1hour' -> ('hours', '1')
        - 'day', '1day' -> ('days', '1')
        - 'week', '1week' -> ('weeks', '1')
        - 'month', '1month' -> ('months', '1')
        """
        interval = interval.lower().strip()
        
        # Handle minute intervals
        if 'minute' in interval:
            num = interval.replace('minute', '').strip() or '1'
            return ('minutes', num)
        
        # Handle hour intervals
        if 'hour' in interval:
            num = interval.replace('hour', '').strip() or '1'
            return ('hours', num)
        
        # Handle day intervals
        if interval in ('day', '1day', 'days', '1d', 'd'):
            return ('days', '1')
        
        # Handle week intervals
        if interval in ('week', '1week', 'weeks', '1w', 'w'):
            return ('weeks', '1')
        
        # Handle month intervals
        if interval in ('month', '1month', 'months', '1m', 'm'):
            return ('months', '1')
        
        # Default to daily
        return ('days', '1')
    
    def get_historical_candles(self, instrument_key: str, interval: str,
                               to_date: str, from_date: str = None) -> list:
        """
        Get historical candles using V3 API.
        Reference: https://upstox.com/developer/api-documentation/v3/get-historical-candle-data
        
        V3 API provides:
        - minutes: 1-300, history from Jan 2022, max 1 month (1-15min) or 1 quarter (>15min)
        - hours: 1-5, history from Jan 2022, max 1 quarter
        - days: 1, history from Jan 2000, max 1 decade
        - weeks: 1, history from Jan 2000, no limit
        - months: 1, history from Jan 2000, no limit
        """
        try:
            unit, interval_num = self._parse_interval_v3(interval)
            logger.info(f"V3 API: {instrument_key}, unit={unit}, interval={interval_num}, to={to_date}, from={from_date}")
            
            if from_date:
                response = self.history_v3_api.get_historical_candle_data1(
                    instrument_key, unit, interval_num, to_date, from_date
                )
            else:
                response = self.history_v3_api.get_historical_candle_data(
                    instrument_key, unit, interval_num, to_date
                )
            
            if response.status == 'success' and response.data:
                return response.data.candles or []
            return []
        except ApiException as e:
            logger.error(f"Historical candles V3 error: {e}")
            return []
    
    def get_intraday_candles(self, instrument_key: str, interval: str = '1minute') -> list:
        """
        Get intraday candles using V3 API.
        Reference: https://upstox.com/developer/api-documentation/v3/get-historical-candle-data
        """
        try:
            unit, interval_num = self._parse_interval_v3(interval)
            logger.info(f"V3 Intraday API: {instrument_key}, unit={unit}, interval={interval_num}")
            
            response = self.history_v3_api.get_intra_day_candle_data(
                instrument_key, unit, interval_num
            )
            if response.status == 'success' and response.data:
                return response.data.candles or []
            return []
        except ApiException as e:
            logger.error(f"Intraday candles V3 error: {e}")
            return []
    
    # ==================== OPTIONS APIs ====================
    def get_option_chain(self, instrument_key: str, expiry_date: str) -> list:
        try:
            response = self.options_api.get_put_call_option_chain(instrument_key, expiry_date)
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return []
        except ApiException as e:
            logger.error(f"Option chain error: {e}")
            return []
    
    def get_option_contracts(self, instrument_key: str, expiry_date: str = None) -> list:
        try:
            response = self.options_api.get_option_contracts(instrument_key, expiry_date=expiry_date)
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return []
        except ApiException as e:
            logger.error(f"Option contracts error: {e}")
            return []
    
    # ==================== MARKET INFO APIs ====================
    def get_holidays(self, date: str = None) -> list:
        try:
            if date:
                response = self.market_api.get_holiday(date)
            else:
                response = self.market_api.get_holidays()
            
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return []
        except ApiException as e:
            logger.error(f"Get holidays error: {e}")
            return []
    
    def get_exchange_timings(self, date: str) -> list:
        try:
            response = self.market_api.get_exchange_timings(date)
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return []
        except ApiException as e:
            logger.error(f"Exchange timings error: {e}")
            return []
    
    def get_market_status(self, exchange: str = 'NSE') -> dict:
        try:
            response = self.market_api.get_market_status(exchange)
            if response.status == 'success' and response.data:
                data = self._to_dict(response.data)
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
                return data if isinstance(data, dict) else {}
            return {}
        except ApiException as e:
            logger.error(f"Market status error: {e}")
            return {}
    
    # ==================== CHARGES APIs ====================
    def get_brokerage(self, instrument_key: str, quantity: int, product: str,
                     transaction_type: str, price: float) -> dict:
        try:
            response = self.charge_api.get_brokerage(
                instrument_key, quantity, product, transaction_type, price, API_VERSION
            )
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return {}
        except ApiException as e:
            logger.error(f"Get brokerage error: {e}")
            return {}
    
    # ==================== P&L APIs ====================
    def get_pnl_summary(self, segment: str, financial_year: str,
                        from_date: str = None, to_date: str = None) -> dict:
        try:
            response = self.pnl_api.get_trade_wise_profit_and_loss_meta_data(
                segment, financial_year, API_VERSION, from_date=from_date, to_date=to_date
            )
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return {}
        except ApiException as e:
            logger.error(f"P&L summary error: {e}")
            return {}
    
    def get_pnl_details(self, segment: str, financial_year: str,
                        page_number: int = 1, page_size: int = 100,
                        from_date: str = None, to_date: str = None) -> list:
        try:
            response = self.pnl_api.get_trade_wise_profit_and_loss_data(
                segment, financial_year, page_number, page_size, API_VERSION,
                from_date=from_date, to_date=to_date
            )
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return []
        except ApiException as e:
            logger.error(f"P&L details error: {e}")
            return []
    
    def get_pnl_charges(self, segment: str, financial_year: str,
                        from_date: str = None, to_date: str = None) -> dict:
        try:
            response = self.pnl_api.get_profit_and_loss_charges(
                segment, financial_year, API_VERSION, from_date=from_date, to_date=to_date
            )
            if response.status == 'success' and response.data:
                return self._to_dict(response.data)
            return {}
        except ApiException as e:
            logger.error(f"P&L charges error: {e}")
            return {}


# Global API instance
api = UpstoxAPI()


# ==================== WEBSOCKET STREAMING ====================
class MarketDataStream:
    """Real-time market data streaming"""
    
    def __init__(self, api_instance: UpstoxAPI):
        self.api = api_instance
        self.streamer = None
        self.subscribed_instruments = set()
        self.running = False
    
    def start(self, instruments: list, mode: str = 'full'):
        if not self.api.api_client:
            logger.error("API client not initialized")
            return False
        
        try:
            self.streamer = MarketDataStreamerV3(
                api_client=self.api.api_client,
                instrumentKeys=instruments,
                mode=mode
            )
            
            self.streamer.on("open", self._on_open)
            self.streamer.on("message", self._on_message)
            self.streamer.on("error", self._on_error)
            self.streamer.on("close", self._on_close)
            
            self.streamer.auto_reconnect(True, 10, 5)
            
            self.running = True
            self.subscribed_instruments = set(instruments)
            
            # Run in background thread
            threading.Thread(target=self.streamer.connect, daemon=True).start()
            
            logger.info(f"Market data stream started for {len(instruments)} instruments")
            return True
        except Exception as e:
            logger.error(f"Start stream error: {e}")
            return False
    
    def subscribe(self, instruments: list, mode: str = 'full'):
        if self.streamer:
            self.streamer.subscribe(instruments, mode)
            self.subscribed_instruments.update(instruments)
    
    def unsubscribe(self, instruments: list):
        if self.streamer:
            self.streamer.unsubscribe(instruments)
            self.subscribed_instruments.difference_update(instruments)
    
    def stop(self):
        self.running = False
        if self.streamer:
            try:
                self.streamer.disconnect()
            except:
                pass
    
    def _on_open(self):
        logger.info("Market data WebSocket connected")
        socketio.emit('stream_status', {'status': 'connected'})
    
    def _on_message(self, message):
        try:
            if 'feeds' in message:
                for instrument_key, feed in message['feeds'].items():
                    if 'ff' in feed and 'marketFF' in feed['ff']:
                        market = feed['ff']['marketFF']
                        
                        tick = {
                            'instrument_key': instrument_key,
                            'timestamp': datetime.now(IST).isoformat(),
                            'ltp': float(market.get('ltpc', {}).get('ltp', 0)),
                            'ltt': market.get('ltpc', {}).get('ltt', ''),
                            'ltq': int(market.get('ltpc', {}).get('ltq', 0)),
                            'cp': float(market.get('ltpc', {}).get('cp', 0)),
                            'volume': int(market.get('marketOHLC', {}).get('ohlc', [{}])[0].get('volume', 0)) if market.get('marketOHLC') else 0,
                            'oi': int(market.get('eFeedDetails', {}).get('open_interest', 0)) if market.get('eFeedDetails') else 0,
                            'ohlc': market.get('marketOHLC', {}).get('ohlc', []),
                            'depth': market.get('marketLevel5', {}),
                        }
                        
                        socketio.emit('market_data', tick)
        except Exception as e:
            logger.error(f"Message parse error: {e}")
    
    def _on_error(self, error):
        logger.error(f"Market data WebSocket error: {error}")
        socketio.emit('stream_error', {'error': str(error)})
    
    def _on_close(self):
        logger.info("Market data WebSocket closed")
        socketio.emit('stream_status', {'status': 'disconnected'})


class PortfolioStream:
    """Real-time portfolio/order updates streaming"""
    
    def __init__(self, api_instance: UpstoxAPI):
        self.api = api_instance
        self.streamer = None
        self.running = False
    
    def start(self, order_update=True, position_update=True, holding_update=True):
        if not self.api.api_client:
            logger.error("API client not initialized")
            return False
        
        try:
            self.streamer = PortfolioDataStreamer(
                api_client=self.api.api_client,
                order_update=order_update,
                position_update=position_update,
                holding_update=holding_update
            )
            
            self.streamer.on("open", self._on_open)
            self.streamer.on("message", self._on_message)
            self.streamer.on("error", self._on_error)
            self.streamer.on("close", self._on_close)
            
            self.streamer.auto_reconnect(True, 10, 5)
            
            self.running = True
            
            threading.Thread(target=self.streamer.connect, daemon=True).start()
            
            logger.info("Portfolio stream started")
            return True
        except Exception as e:
            logger.error(f"Start portfolio stream error: {e}")
            return False
    
    def stop(self):
        self.running = False
        if self.streamer:
            try:
                self.streamer.disconnect()
            except:
                pass
    
    def _on_open(self):
        logger.info("Portfolio WebSocket connected")
        socketio.emit('portfolio_stream_status', {'status': 'connected'})
    
    def _on_message(self, message):
        try:
            socketio.emit('portfolio_update', message)
        except Exception as e:
            logger.error(f"Portfolio message error: {e}")
    
    def _on_error(self, error):
        logger.error(f"Portfolio WebSocket error: {error}")
    
    def _on_close(self):
        logger.info("Portfolio WebSocket closed")


# Global streams
market_stream = None
portfolio_stream = None


# ==================== TECHNICAL ANALYSIS ====================
def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate technical indicators"""
    
    # Reset index to ensure proper sequential access
    df = df.reset_index(drop=True)
    
    # RSI using Exponential Moving Average (standard approach)
    period = 14
    
    # Need at least 'period' data points for RSI
    if len(df) < period:
        df['rsi'] = np.nan
        df['ema9'] = df['close']
        df['ema21'] = df['close']
        df['ema50'] = df['close']
        df['ema200'] = df['close']
        df['macd'] = 0
        df['macd_signal'] = 0
        df['macd_histogram'] = 0
        df['bb_middle'] = df['close']
        df['bb_upper'] = df['close']
        df['bb_lower'] = df['close']
        df['atr'] = 0
        df['volume_sma'] = df['volume']
        return df
    
    # Calculate price changes
    delta = df['close'].diff()
    
    # Separate gains and losses
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    
    # Use EMA for smoother RSI (Wilder's method uses alpha = 1/period)
    alpha = 1.0 / period
    
    avg_gain = gain.ewm(alpha=alpha, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=alpha, min_periods=period, adjust=False).mean()
    
    # Calculate RS (Relative Strength)
    epsilon = 1e-10
    rs = avg_gain / (avg_loss + epsilon)
    
    # Calculate RSI
    rsi = 100 - (100 / (1 + rs))
    
    # Set first period-1 values to NaN using iloc (safer than loc with potentially non-sequential index)
    rsi.iloc[:period-1] = np.nan
    
    df['rsi'] = rsi.clip(0, 100)
    
    # EMAs
    df['ema9'] = df['close'].ewm(span=9, adjust=False).mean()
    df['ema21'] = df['close'].ewm(span=21, adjust=False).mean()
    df['ema50'] = df['close'].ewm(span=50, adjust=False).mean()
    df['ema200'] = df['close'].ewm(span=200, adjust=False).mean()
    
    # MACD
    ema12 = df['close'].ewm(span=12, adjust=False).mean()
    ema26 = df['close'].ewm(span=26, adjust=False).mean()
    df['macd'] = ema12 - ema26
    df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
    df['macd_histogram'] = df['macd'] - df['macd_signal']
    
    # Bollinger Bands
    df['bb_middle'] = df['close'].rolling(window=20).mean()
    bb_std = df['close'].rolling(window=20).std()
    df['bb_upper'] = df['bb_middle'] + (bb_std * 2)
    df['bb_lower'] = df['bb_middle'] - (bb_std * 2)
    
    # ATR (Average True Range)
    high_low = df['high'] - df['low']
    high_close = np.abs(df['high'] - df['close'].shift())
    low_close = np.abs(df['low'] - df['close'].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df['atr'] = tr.rolling(window=14).mean()
    
    # Volume SMA
    df['volume_sma'] = df['volume'].rolling(window=20).mean()
    
    return df


def generate_signals(df: pd.DataFrame, interval: str = 'day') -> list:
    """Generate trading signals based on strategies with proper entry/exit pairing"""
    signals = []
    
    df = df.copy()
    df['prev_rsi'] = df['rsi'].shift(1)
    df['prev_high'] = df['high'].shift(1)
    df['prev_low'] = df['low'].shift(1)
    df['prev_close'] = df['close'].shift(1)
    
    # ===================== ADAPTIVE TREND DETECTION FOR BREAKOUT =====================
    # Adjust parameters based on timeframe to reduce noise on lower intervals
    
    # Determine lookback periods based on interval
    is_minute = 'minute' in interval.lower()
    is_hourly = 'hour' in interval.lower()
    
    if is_minute:
        # For minute charts: use longer lookbacks to filter noise
        ema_period = 50  # Longer EMA for smoother trend
        slope_lookback = 10  # More candles for slope calculation
        slope_threshold = 0.05  # Lower threshold (5bp)
        pattern_lookback = 10  # More candles for pattern detection
    elif is_hourly:
        ema_period = 30
        slope_lookback = 5
        slope_threshold = 0.08
        pattern_lookback = 7
    else:
        # Daily/Weekly - original settings
        ema_period = 20
        slope_lookback = 3
        slope_threshold = 0.1
        pattern_lookback = 5
    
    df['ema_trend'] = df['close'].ewm(span=ema_period, adjust=False).mean()
    df['ema_trend_prev'] = df['ema_trend'].shift(1)
    df['ema_slope'] = (df['ema_trend'] - df['ema_trend'].shift(slope_lookback)) / df['ema_trend'].shift(slope_lookback) * 100
    
    # Track higher highs/higher lows for uptrend
    df['higher_high'] = df['high'] > df['high'].shift(1)
    df['higher_low'] = df['low'] > df['low'].shift(1)
    df['lower_high'] = df['high'] < df['high'].shift(1)
    df['lower_low'] = df['low'] < df['low'].shift(1)
    
    # Count bullish/bearish patterns
    df['bullish_count'] = (df['higher_high'].rolling(pattern_lookback).sum() + df['higher_low'].rolling(pattern_lookback).sum())
    df['bearish_count'] = (df['lower_high'].rolling(pattern_lookback).sum() + df['lower_low'].rolling(pattern_lookback).sum())
    
    # Determine trend state with adaptive threshold
    def get_trend(row):
        if pd.isna(row['ema_slope']) or pd.isna(row['bullish_count']):
            return 'NEUTRAL'
        
        # Strong trend: slope + price position + pattern confirmation
        if row['ema_slope'] > slope_threshold and row['close'] > row['ema_trend'] and row['bullish_count'] > row['bearish_count']:
            return 'UPTREND'
        elif row['ema_slope'] < -slope_threshold and row['close'] < row['ema_trend'] and row['bearish_count'] > row['bullish_count']:
            return 'DOWNTREND'
        else:
            return 'NEUTRAL'
    
    df['trend'] = df.apply(get_trend, axis=1)
    df['prev_trend'] = df['trend'].shift(1)
    
    # Track position state for each strategy to ensure proper BUY/SELL alternation
    position_state = {
        'RSI': None,           # None, 'LONG'
        'RANGE_BREAKOUT': None,
        'EMA': None,
    }
    
    # Track entry prices for exit calculations
    entry_prices = {
        'RSI': 0,
        'RANGE_BREAKOUT': 0,
        'EMA': 0,
    }
    
    for idx, row in df.iterrows():
        # Skip if RSI values are not available
        curr_rsi = row.get('rsi')
        prev_rsi = row.get('prev_rsi')
        has_valid_rsi = pd.notna(curr_rsi) and pd.notna(prev_rsi)
        
        # ===================== RSI STRATEGY =====================
        # RSI Cross 30 (Buy) - Only if not already in position
        if position_state['RSI'] is None and has_valid_rsi:
            # Primary condition: RSI crosses above 30 from oversold
            rsi_cross_30 = prev_rsi <= 30 and curr_rsi > 30
            
            # Alternative: RSI bouncing from near-oversold with momentum (RSI < 40 and rising)
            rsi_momentum = prev_rsi < 40 and curr_rsi > prev_rsi + 3 and curr_rsi > 35
            
            # Alternative: RSI making higher low in oversold zone and breaking out
            rsi_recovery = prev_rsi < 35 and curr_rsi > 40
            
            if (rsi_cross_30 or rsi_momentum or rsi_recovery):
                # Confirm with price action
                if row['close'] > row['prev_high'] or row['close'] > row['prev_close']:
                    entry_type = "Cross 30" if rsi_cross_30 else ("Momentum" if rsi_momentum else "Recovery")
                    signals.append({
                        'time': int(row['unix_time']),
                        'type': 'BUY',
                        'strategy': 'RSI_CROSS_30',
                        'label': f"BUY @ {row['close']:.2f} (RSI {entry_type}: {curr_rsi:.1f})",
                        'price': float(row['close']),
                        'rsi': float(curr_rsi)
                    })
                    position_state['RSI'] = 'LONG'
                    entry_prices['RSI'] = float(row['close'])
        
        # RSI Exit conditions (Sell) - Only if in position
        elif position_state['RSI'] == 'LONG' and has_valid_rsi:
            exit_signal = False
            exit_reason = ''
            
            # Exit 1: RSI crosses above 70 (overbought)
            if prev_rsi < 70 and curr_rsi >= 70:
                exit_signal = True
                exit_reason = f"RSI Overbought: {curr_rsi:.1f}"
            
            # Exit 2: RSI losing momentum from high (RSI was > 60 and drops > 5 points)
            elif prev_rsi > 60 and curr_rsi < prev_rsi - 5:
                exit_signal = True
                exit_reason = f"RSI Weakening: {curr_rsi:.1f}"
            
            # Exit 3: Stop loss - price drops 2.5% below entry
            elif row['close'] < entry_prices['RSI'] * 0.975:
                exit_signal = True
                exit_reason = "Stop Loss -2.5%"
            
            # Exit 4: Take profit - price rises 4% above entry
            elif row['close'] > entry_prices['RSI'] * 1.04:
                exit_signal = True
                exit_reason = "Target +4%"
            
            if exit_signal:
                pnl = ((row['close'] - entry_prices['RSI']) / entry_prices['RSI'] * 100)
                signals.append({
                    'time': int(row['unix_time']),
                    'type': 'SELL',
                    'strategy': 'RSI_CROSS_70',
                    'label': f"SELL @ {row['close']:.2f} ({exit_reason}, P&L: {pnl:+.1f}%)",
                    'price': float(row['close']),
                    'rsi': float(curr_rsi)
                })
                position_state['RSI'] = None
        
        # ===================== TREND BREAKOUT STRATEGY =====================
        # BUY: When trend changes from NEUTRAL/DOWNTREND to UPTREND
        if position_state['RANGE_BREAKOUT'] is None:
            prev_trend = row.get('prev_trend')
            curr_trend = row.get('trend')
            
            if pd.notna(prev_trend) and pd.notna(curr_trend):
                # Trend change from neutral/down to up
                if prev_trend in ('NEUTRAL', 'DOWNTREND') and curr_trend == 'UPTREND':
                    signals.append({
                        'time': int(row['unix_time']),
                        'type': 'BUY',
                        'strategy': 'RANGE_BREAKOUT',
                        'label': f"BUY @ {row['close']:.2f} (Trend: {prev_trend}→UPTREND)",
                        'price': float(row['close']),
                        'trend': curr_trend
                    })
                    position_state['RANGE_BREAKOUT'] = 'LONG'
                    entry_prices['RANGE_BREAKOUT'] = float(row['close'])
        
        # SELL: When trend changes from UPTREND to NEUTRAL/DOWNTREND OR stop loss/take profit
        elif position_state['RANGE_BREAKOUT'] == 'LONG':
            exit_signal = False
            exit_reason = ''
            curr_trend = row.get('trend')
            prev_trend = row.get('prev_trend')
            
            # Exit 1: Trend reversal - from uptrend to neutral/downtrend
            if pd.notna(prev_trend) and pd.notna(curr_trend):
                if prev_trend == 'UPTREND' and curr_trend in ('NEUTRAL', 'DOWNTREND'):
                    exit_signal = True
                    exit_reason = f"Trend: UPTREND→{curr_trend}"
            
            # Exit 2: Stop loss - 2.5% below entry
            if not exit_signal and row['close'] < entry_prices['RANGE_BREAKOUT'] * 0.975:
                exit_signal = True
                exit_reason = "Stop Loss -2.5%"
            
            # Exit 3: Take profit - 5% above entry
            if not exit_signal and row['close'] > entry_prices['RANGE_BREAKOUT'] * 1.05:
                exit_signal = True
                exit_reason = "Target +5%"
            
            if exit_signal:
                pnl = ((row['close'] - entry_prices['RANGE_BREAKOUT']) / entry_prices['RANGE_BREAKOUT'] * 100)
                signals.append({
                    'time': int(row['unix_time']),
                    'type': 'SELL',
                    'strategy': 'RANGE_BREAKOUT',
                    'label': f"SELL @ {row['close']:.2f} ({exit_reason}, P&L: {pnl:+.1f}%)",
                    'price': float(row['close'])
                })
                position_state['RANGE_BREAKOUT'] = None
        
        # ===================== EMA CROSSOVER STRATEGY =====================
        if pd.notna(row.get('ema9')) and pd.notna(row.get('ema21')):
            prev_ema9 = df.at[idx - 1, 'ema9'] if idx > 0 else None
            prev_ema21 = df.at[idx - 1, 'ema21'] if idx > 0 else None
            
            if prev_ema9 and prev_ema21:
                # BUY: EMA9 crosses above EMA21 (bullish crossover)
                if position_state['EMA'] is None:
                    if prev_ema9 <= prev_ema21 and row['ema9'] > row['ema21']:
                        signals.append({
                            'time': int(row['unix_time']),
                            'type': 'BUY',
                            'strategy': 'EMA_CROSSOVER_BUY',
                            'label': f"BUY @ {row['close']:.2f} (EMA9 > EMA21)",
                            'price': float(row['close'])
                        })
                        position_state['EMA'] = 'LONG'
                        entry_prices['EMA'] = float(row['close'])
                
                # SELL: EMA9 crosses below EMA21 (bearish crossover)
                elif position_state['EMA'] == 'LONG':
                    if prev_ema9 >= prev_ema21 and row['ema9'] < row['ema21']:
                        pnl = ((row['close'] - entry_prices['EMA']) / entry_prices['EMA'] * 100)
                        signals.append({
                            'time': int(row['unix_time']),
                            'type': 'SELL',
                            'strategy': 'EMA_CROSSOVER_SELL',
                            'label': f"SELL @ {row['close']:.2f} (EMA9 < EMA21, P&L: {pnl:+.1f}%)",
                            'price': float(row['close'])
                        })
                        position_state['EMA'] = None
    
    return signals


# ==================== FLASK ROUTES ====================

# Auth routes
@app.route('/api/auth/status')
def auth_status():
    # If not authenticated in memory, try loading from cached token file
    if not api.is_authenticated():
        cached = TokenStore.load()
        if cached:
            api.access_token = cached['access_token']
            api._setup_client()
            if api._verify_token():
                logger.info("Loaded auth from cached token file")
            else:
                TokenStore.clear()
                api.access_token = None
    
    return jsonify({
        'authenticated': api.is_authenticated(),
        'user': api._user_info if api.is_authenticated() else None
    })

@app.route('/api/auth/login')
def auth_login():
    result = api.authenticate()
    if result.get('auth_url'):
        return jsonify(result)
    return jsonify(result)

@app.route('/callback')
@app.route('/api/auth/callback')
def auth_callback():
    """Handle OAuth callback from Upstox"""
    code = request.args.get('code')
    error = request.args.get('error')
    
    if error:
        logger.error(f"OAuth error: {error}")
        return f"""
        <html>
        <head><title>Authentication Error</title></head>
        <body style="font-family: sans-serif; display: flex; justify-content: center; align-items: center; height: 100vh; background: #0d1117; color: #f0f0f0;">
            <div style="text-align: center;">
                <h1 style="color: #f85149;">❌ Authentication Error</h1>
                <p>{error}</p>
                <a href="/" style="color: #58a6ff;">← Back to Home</a>
            </div>
        </body>
        </html>
        """, 400
    
    if code:
        logger.info(f"Received auth code: {code[:10]}...")
        result = api.authenticate(auth_code=code)
        if result.get('success'):
            logger.info("✅ Authentication successful!")
            return redirect('/')
        
        error_msg = result.get('error', 'Unknown error')
        logger.error(f"Authentication failed: {error_msg}")
        return f"""
        <html>
        <head><title>Authentication Failed</title></head>
        <body style="font-family: sans-serif; display: flex; justify-content: center; align-items: center; height: 100vh; background: #0d1117; color: #f0f0f0;">
            <div style="text-align: center;">
                <h1 style="color: #f85149;">❌ Authentication Failed</h1>
                <p>{error_msg}</p>
                <a href="/login" style="color: #58a6ff;">← Try Again</a>
            </div>
        </body>
        </html>
        """, 400
    
    return "No authorization code provided", 400

@app.route('/api/auth/logout')
def auth_logout():
    TokenStore.clear()
    api.access_token = None
    api.api_client = None
    api._apis.clear()
    return jsonify({'success': True})

# User routes
@app.route('/api/user/profile')
def user_profile():
    profile = api.get_profile()
    return jsonify(profile or {})

@app.route('/api/user/funds')
def user_funds():
    segment = request.args.get('segment')
    funds = api.get_funds(segment)
    return jsonify(funds)

# Portfolio routes
@app.route('/api/portfolio/holdings')
def portfolio_holdings():
    holdings = api.get_holdings()
    return jsonify(holdings)

@app.route('/api/portfolio/positions')
def portfolio_positions():
    positions = api.get_positions()
    return jsonify(positions)

@app.route('/api/portfolio/convert', methods=['POST'])
def portfolio_convert():
    data = request.json
    result = api.convert_position(
        data['instrument_key'],
        data['old_product'],
        data['new_product'],
        data['transaction_type'],
        data['quantity']
    )
    return jsonify(result)

# Order routes
@app.route('/api/orders')
def orders_list():
    orders = api.get_order_book()
    return jsonify(orders)

@app.route('/api/orders', methods=['POST'])
def orders_place():
    # READ-ONLY MODE CHECK
    if config.READ_ONLY_MODE:
        logger.warning("Order placement blocked - READ_ONLY_MODE is enabled")
        return jsonify({'success': False, 'error': 'Trading is disabled. App is in READ-ONLY mode.'}), 403
    
    data = request.json
    result = api.place_order(
        data['instrument_key'],
        data['quantity'],
        data['side'],
        order_type=data.get('order_type', 'MARKET'),
        price=data.get('price', 0),
        trigger_price=data.get('trigger_price', 0),
        product=data.get('product', 'I'),
        validity=data.get('validity', 'DAY'),
        disclosed_quantity=data.get('disclosed_quantity', 0),
        is_amo=data.get('is_amo', False),
        tag=data.get('tag')
    )
    return jsonify(result)

@app.route('/api/orders/<order_id>', methods=['PUT'])
def orders_modify(order_id):
    if config.READ_ONLY_MODE:
        return jsonify({'success': False, 'error': 'Trading is disabled. App is in READ-ONLY mode.'}), 403
    
    data = request.json
    result = api.modify_order(
        order_id,
        quantity=data.get('quantity'),
        price=data.get('price'),
        order_type=data.get('order_type'),
        trigger_price=data.get('trigger_price'),
        validity=data.get('validity'),
        disclosed_quantity=data.get('disclosed_quantity')
    )
    return jsonify(result)

@app.route('/api/orders/<order_id>', methods=['DELETE'])
def orders_cancel(order_id):
    if config.READ_ONLY_MODE:
        return jsonify({'success': False, 'error': 'Trading is disabled. App is in READ-ONLY mode.'}), 403
    
    result = api.cancel_order(order_id)
    return jsonify(result)

@app.route('/api/orders/<order_id>/history')
def orders_history(order_id):
    history = api.get_order_history(order_id=order_id)
    return jsonify(history)

@app.route('/api/orders/exit-all', methods=['POST'])
def orders_exit_all():
    if config.READ_ONLY_MODE:
        return jsonify({'success': False, 'error': 'Trading is disabled. App is in READ-ONLY mode.'}), 403
    
    segment = request.json.get('segment') if request.json else None
    result = api.exit_all_positions(segment)
    return jsonify(result)

@app.route('/api/trades')
def trades_list():
    trades = api.get_trades()
    return jsonify(trades)

# GTT Orders
@app.route('/api/gtt')
def gtt_list():
    orders = api.get_gtt_orders()
    return jsonify(orders)

@app.route('/api/gtt', methods=['POST'])
def gtt_place():
    if config.READ_ONLY_MODE:
        return jsonify({'success': False, 'error': 'Trading is disabled. App is in READ-ONLY mode.'}), 403
    
    data = request.json
    result = api.place_gtt_order(
        data['instrument_key'],
        data['trigger_price'],
        data['transaction_type'],
        data['quantity'],
        price=data.get('price'),
        order_type=data.get('order_type', 'LIMIT'),
        product=data.get('product', 'D')
    )
    return jsonify(result)

@app.route('/api/gtt/<gtt_order_id>', methods=['DELETE'])
def gtt_cancel(gtt_order_id):
    if config.READ_ONLY_MODE:
        return jsonify({'success': False, 'error': 'Trading is disabled. App is in READ-ONLY mode.'}), 403
    
    result = api.cancel_gtt_order(gtt_order_id)
    return jsonify(result)

# Market Data routes
@app.route('/api/market/quotes')
def market_quotes():
    symbols = request.args.get('symbols', '').split(',')
    quotes = api.get_quotes(symbols)
    return jsonify(quotes)

@app.route('/api/market/ltp')
def market_ltp():
    symbols = request.args.get('symbols', '').split(',')
    ltp = api.get_ltp(symbols)
    return jsonify(ltp)

@app.route('/api/market/ohlc')
def market_ohlc():
    symbols = request.args.get('symbols', '').split(',')
    interval = request.args.get('interval', '1d')
    ohlc = api.get_ohlc(symbols, interval)
    return jsonify(ohlc)

@app.route('/api/market/candles/<path:instrument_key>')
def market_candles(instrument_key):
    try:
        interval = request.args.get('interval', 'day')
        to_date = request.args.get('to_date', datetime.now(IST).strftime('%Y-%m-%d'))
        from_date = request.args.get('from_date')
        limit = int(request.args.get('limit', 500))
        
        logger.info(f"Fetching candles for {instrument_key}, interval={interval}")
        
        # Auto-calculate from_date based on interval if not provided
        # Upstox V3 API limits:
        #   1-15 minute: 1 month history
        #   >15 minute (30min): 3 months history  
        #   1 hour: 3 months history
        #   day/week/month: 10 years history
        if not from_date:
            now = datetime.now(IST)
            interval_lower = interval.lower()
            
            # Extract minute value if it's a minute interval
            if 'minute' in interval_lower:
                try:
                    mins = int(interval_lower.replace('minute', '').strip() or '1')
                except:
                    mins = 1
                
                if mins <= 15:
                    # 1-15 minute: get last 25 days (within 1 month limit)
                    from_date = (now - timedelta(days=25)).strftime('%Y-%m-%d')
                else:
                    # 30 minute: get last 80 days (within 3 month limit)
                    from_date = (now - timedelta(days=80)).strftime('%Y-%m-%d')
            elif 'hour' in interval_lower:
                # Hourly: get last 80 days (within 3 month limit)
                from_date = (now - timedelta(days=80)).strftime('%Y-%m-%d')
            elif interval_lower in ('day', '1day', 'week', '1week'):
                # Daily/weekly: get last 2 years
                from_date = (now - timedelta(days=730)).strftime('%Y-%m-%d')
            else:
                # Monthly: get last 5 years
                from_date = (now - timedelta(days=1825)).strftime('%Y-%m-%d')
        
        # Skip cache for minute intervals to always get fresh data
        is_minute_interval = 'minute' in interval.lower()
        
        if not is_minute_interval:
            # Try cache first for non-minute intervals
            cached = db.get_candles(instrument_key, interval, limit)
            if cached and len(cached) >= limit // 2:
                logger.info(f"Using {len(cached)} cached candles")
                return jsonify(format_candles_for_chart(cached, interval, instrument_key))
        
        # Fetch from API
        logger.info(f"Fetching from API: {instrument_key}, interval={interval}, from={from_date}, to={to_date}")
        candles = api.get_historical_candles(instrument_key, interval, to_date, from_date)
        
        if candles:
            logger.info(f"Fetched {len(candles)} candles from API")
            db.save_candles(instrument_key, interval, candles)
            return jsonify(format_candles_for_chart(candles, interval, instrument_key))
        
        logger.warning(f"No candles returned for {instrument_key}")
        return jsonify({'candles': [], 'volume': [], 'rsi': [], 'signals': [], 'interval': interval})
    except Exception as e:
        logger.error(f"Error fetching candles for {instrument_key}: {e}")
        return jsonify({'error': str(e), 'candles': [], 'volume': [], 'rsi': [], 'signals': [], 'interval': interval}), 500

@app.route('/api/market/intraday/<path:instrument_key>')
def market_intraday(instrument_key):
    try:
        interval = request.args.get('interval', '1minute')
        logger.info(f"Fetching intraday data for {instrument_key}, interval={interval}")
        
        candles = api.get_intraday_candles(instrument_key, interval)
        
        if candles:
            logger.info(f"Fetched {len(candles)} intraday candles")
            db.save_candles(instrument_key, interval, candles)
            return jsonify(format_candles_for_chart(candles, interval, instrument_key))
        
        logger.warning(f"No intraday candles for {instrument_key}")
        return jsonify({'candles': [], 'volume': [], 'rsi': [], 'signals': [], 'interval': interval})
    except Exception as e:
        logger.error(f"Error fetching intraday for {instrument_key}: {e}")
        return jsonify({'error': str(e), 'candles': [], 'volume': [], 'rsi': [], 'signals': [], 'interval': interval}), 500

def format_candles_for_chart(candles: list, interval: str, instrument_key: str = None) -> dict:
    """Format candles for TradingView chart and send notifications for live signals"""
    IST_OFFSET = 5 * 3600 + 30 * 60  # 5:30 in seconds
    
    formatted = []
    volume_data = []
    
    for c in candles:
        try:
            # Parse timestamp
            if isinstance(c[0], str):
                if 'T' in c[0]:
                    dt = datetime.fromisoformat(c[0].replace('Z', '+00:00'))
                else:
                    dt = datetime.strptime(c[0], "%Y-%m-%d")
                ts = int(dt.timestamp()) + IST_OFFSET
            else:
                ts = int(c[0])
            
            formatted.append({
                'time': ts,
                'open': float(c[1]),
                'high': float(c[2]),
                'low': float(c[3]),
                'close': float(c[4])
            })
            
            volume_data.append({
                'time': ts,
                'value': int(c[5]) if len(c) > 5 else 0,
                'color': '#3fb98d' if float(c[4]) >= float(c[1]) else '#f85149'
            })
        except:
            continue
    
    # Sort data by time BEFORE calculating indicators (critical for RSI accuracy)
    formatted.sort(key=lambda x: x['time'])
    volume_data.sort(key=lambda x: x['time'])
    
    # Calculate indicators
    if len(formatted) > 14:
        df = pd.DataFrame([{
            'timestamp': f['time'],
            'open': f['open'],
            'high': f['high'],
            'low': f['low'],
            'close': f['close'],
            'volume': volume_data[i]['value'] if i < len(volume_data) else 0,
            'unix_time': f['time']
        } for i, f in enumerate(formatted)])
        
        # Sort by timestamp to ensure RSI is calculated on properly ordered data
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        df = calculate_indicators(df)
        
        rsi_data = [{'time': int(row['unix_time']), 'value': float(row['rsi'])} 
                    for _, row in df.iterrows() if pd.notna(row['rsi'])]
        
        signals = generate_signals(df, interval)
        
        # Check for live signals and send notifications (only during market hours)
        if signals and instrument_key and is_market_open():
            now = datetime.now(IST)
            current_ts = int(now.timestamp())
            
            # Consider signals in last 5 minutes as "live"
            five_mins_ago = current_ts - 300
            
            for signal in signals:
                if signal.get('time', 0) >= five_mins_ago:
                    # Check if strategy is enabled in config
                    strategy = signal.get('strategy', '')
                    strategy_config_key = strategy.lower().replace('_cross_30', '_cross_30').replace('_cross_70', '_cross_70')
                    
                    # Map signal strategy to config key
                    config_mapping = {
                        'RSI_CROSS_30': 'rsi_cross_30',
                        'RSI_CROSS_70': 'rsi_cross_70',
                        'EMA_CROSSOVER_BUY': 'ema_crossover',
                        'EMA_CROSSOVER_SELL': 'ema_crossover',
                        'RANGE_BREAKOUT': 'range_breakout',
                    }
                    
                    config_key = config_mapping.get(strategy, '')
                    
                    if config_key and config.STRATEGIES_ENABLED.get(config_key, False):
                        NotificationManager.notify_signal(signal, instrument_key, is_live=True)
    else:
        rsi_data = []
        signals = []
    
    # Sort by time ascending (oldest first) - required by lightweight-charts
    formatted.sort(key=lambda x: x['time'])
    volume_data.sort(key=lambda x: x['time'])
    
    # Remove duplicates (keep last occurrence for each timestamp)
    seen_times = set()
    unique_formatted = []
    unique_volume = []
    for i in range(len(formatted) - 1, -1, -1):
        t = formatted[i]['time']
        if t not in seen_times:
            seen_times.add(t)
            unique_formatted.insert(0, formatted[i])
            if i < len(volume_data):
                unique_volume.insert(0, volume_data[i])
    
    formatted = unique_formatted
    volume_data = unique_volume
    
    if rsi_data:
        rsi_data.sort(key=lambda x: x['time'])
        seen_times = set()
        unique_rsi = []
        for r in reversed(rsi_data):
            if r['time'] not in seen_times:
                seen_times.add(r['time'])
                unique_rsi.insert(0, r)
        rsi_data = unique_rsi
    
    if signals:
        signals.sort(key=lambda x: x['time'])
    
    return {
        'candles': formatted,
        'volume': volume_data,
        'rsi': rsi_data,
        'signals': signals,
        'interval': interval
    }

# Options routes
@app.route('/api/options/chain/<path:instrument_key>')
def options_chain(instrument_key):
    expiry = request.args.get('expiry')
    if not expiry:
        return jsonify({'error': 'expiry parameter required'}), 400
    
    chain = api.get_option_chain(instrument_key, expiry)
    return jsonify(chain)

@app.route('/api/options/contracts/<path:instrument_key>')
def options_contracts(instrument_key):
    expiry = request.args.get('expiry')
    contracts = api.get_option_contracts(instrument_key, expiry)
    return jsonify(contracts)

# Market Info routes
@app.route('/api/market/status')
def market_status_route():
    exchange = request.args.get('exchange', 'NSE')
    status = api.get_market_status(exchange)
    return jsonify(status)

@app.route('/api/market/holidays')
def market_holidays():
    date = request.args.get('date')
    holidays = api.get_holidays(date)
    return jsonify(holidays)

@app.route('/api/market/timings')
def market_timings():
    date = request.args.get('date', datetime.now(IST).strftime('%Y-%m-%d'))
    timings = api.get_exchange_timings(date)
    return jsonify(timings)

# Charges routes
@app.route('/api/charges/brokerage')
def charges_brokerage():
    instrument_key = request.args.get('instrument_key')
    quantity = int(request.args.get('quantity', 1))
    product = request.args.get('product', 'I')
    transaction_type = request.args.get('transaction_type', 'BUY')
    price = float(request.args.get('price', 0))
    
    brokerage = api.get_brokerage(instrument_key, quantity, product, transaction_type, price)
    return jsonify(brokerage)

# P&L routes
@app.route('/api/pnl/summary')
def pnl_summary():
    segment = request.args.get('segment', 'EQ')
    financial_year = request.args.get('fy', '2425')
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')
    
    summary = api.get_pnl_summary(segment, financial_year, from_date, to_date)
    return jsonify(summary)

@app.route('/api/pnl/details')
def pnl_details():
    segment = request.args.get('segment', 'EQ')
    financial_year = request.args.get('fy', '2425')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 100))
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')
    
    details = api.get_pnl_details(segment, financial_year, page, page_size, from_date, to_date)
    return jsonify(details)

@app.route('/api/pnl/charges')
def pnl_charges():
    segment = request.args.get('segment', 'EQ')
    financial_year = request.args.get('fy', '2425')
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')
    
    charges = api.get_pnl_charges(segment, financial_year, from_date, to_date)
    return jsonify(charges)

# Watchlist routes
@app.route('/api/watchlist')
def watchlist_get():
    watchlist = db.get_watchlist()
    
    # Get LTP for all items
    if watchlist:
        symbols = [w['instrument_key'] for w in watchlist]
        ltp_data = api.get_ltp(symbols)
        
        for item in watchlist:
            key = item['instrument_key']
            if key in ltp_data:
                item['ltp'] = ltp_data[key].get('last_price', 0)
                item['change'] = ltp_data[key].get('change', 0)
                item['change_percent'] = ltp_data[key].get('change_percent', 0)
    
    return jsonify(watchlist)

@app.route('/api/watchlist', methods=['POST'])
def watchlist_add():
    data = request.json
    db.add_to_watchlist(data['instrument_key'], data.get('name', ''), data.get('exchange', ''))
    return jsonify({'success': True})

@app.route('/api/watchlist/<path:instrument_key>', methods=['DELETE'])
def watchlist_remove(instrument_key):
    db.remove_from_watchlist(instrument_key)
    return jsonify({'success': True})


# Watchlist settings endpoints
@app.route('/api/watchlist/settings')
def get_all_watchlist_settings():
    """Get settings for all watchlist items"""
    settings = db.get_watchlist_settings()
    return jsonify(settings)


@app.route('/api/watchlist/settings/<path:instrument_key>')
def get_watchlist_item_settings(instrument_key):
    """Get settings for a specific watchlist item"""
    settings = db.get_watchlist_settings(instrument_key)
    if settings:
        return jsonify(settings)
    return jsonify({'error': 'Settings not found'}), 404


@app.route('/api/watchlist/settings/<path:instrument_key>', methods=['PUT'])
def update_watchlist_item_settings(instrument_key):
    """Update settings for a watchlist item"""
    data = request.json
    db.update_watchlist_settings(
        instrument_key,
        notifications_enabled=data.get('notifications_enabled'),
        strategies=data.get('strategies'),
        interval=data.get('interval')
    )
    return jsonify({'success': True})


# Recent signals endpoint
@app.route('/api/signals/recent')
def get_recent_signals():
    """Get recent signals from watchlist scanner"""
    signals = WatchlistScanner.get_recent_signals()
    return jsonify(signals)


@app.route('/api/signals/clear', methods=['POST'])
def clear_signals():
    """Clear recent signals"""
    WatchlistScanner.clear_recent_signals()
    return jsonify({'success': True})


# Scanner control
@app.route('/api/scanner/status')
def scanner_status():
    """Get watchlist scanner status"""
    return jsonify({
        'running': WatchlistScanner._running,
        'scan_interval': WatchlistScanner._scan_interval,
        'recent_signals_count': len(WatchlistScanner.get_recent_signals())
    })


@app.route('/api/scanner/start', methods=['POST'])
def start_scanner():
    """Start the watchlist scanner"""
    global watchlist_scanner
    if watchlist_scanner is None:
        watchlist_scanner = WatchlistScanner.get_instance()
    watchlist_scanner.start()
    return jsonify({'success': True, 'status': 'started'})


@app.route('/api/scanner/stop', methods=['POST'])
def stop_scanner():
    """Stop the watchlist scanner"""
    global watchlist_scanner
    if watchlist_scanner:
        watchlist_scanner.stop()
    return jsonify({'success': True, 'status': 'stopped'})

# Stream control routes
@app.route('/api/stream/start', methods=['POST'])
def stream_start():
    global market_stream, portfolio_stream
    
    data = request.json or {}
    instruments = data.get('instruments', [config.DEFAULT_INSTRUMENT_KEY])
    mode = data.get('mode', 'full')
    
    if market_stream:
        market_stream.stop()
    
    market_stream = MarketDataStream(api)
    success = market_stream.start(instruments, mode)
    
    # Also start portfolio stream
    if data.get('portfolio', True):
        if portfolio_stream:
            portfolio_stream.stop()
        portfolio_stream = PortfolioStream(api)
        portfolio_stream.start()
    
    return jsonify({'success': success})

@app.route('/api/stream/stop', methods=['POST'])
def stream_stop():
    global market_stream, portfolio_stream
    
    if market_stream:
        market_stream.stop()
    if portfolio_stream:
        portfolio_stream.stop()
    
    return jsonify({'success': True})

@app.route('/api/stream/subscribe', methods=['POST'])
def stream_subscribe():
    global market_stream
    
    data = request.json
    instruments = data.get('instruments', [])
    mode = data.get('mode', 'full')
    
    if market_stream:
        market_stream.subscribe(instruments, mode)
        return jsonify({'success': True})
    
    return jsonify({'success': False, 'error': 'Stream not started'})

@app.route('/api/stream/unsubscribe', methods=['POST'])
def stream_unsubscribe():
    global market_stream
    
    data = request.json
    instruments = data.get('instruments', [])
    
    if market_stream:
        market_stream.unsubscribe(instruments)
        return jsonify({'success': True})
    
    return jsonify({'success': False, 'error': 'Stream not started'})

# ==================== INSTRUMENT MASTER ====================
class InstrumentMaster:
    """
    Instrument search using shares.json file containing all Upstox instruments.
    """
    
    SHARES_FILE = os.path.join(os.path.dirname(__file__), 'shares.json')
    
    def __init__(self):
        self.instruments = []
        self._load_instruments()
    
    def _load_instruments(self):
        """Load instruments from shares.json"""
        try:
            if os.path.exists(self.SHARES_FILE):
                with open(self.SHARES_FILE, 'r') as f:
                    self.instruments = json.load(f)
                logger.info(f"Loaded {len(self.instruments)} instruments from shares.json")
            else:
                logger.warning(f"shares.json not found at {self.SHARES_FILE}")
                self.instruments = []
        except Exception as e:
            logger.error(f"Failed to load shares.json: {e}")
            self.instruments = []
    
    def search(self, query: str, segment: str = None, limit: int = 50) -> list:
        """Search instruments by name/symbol/trading_symbol"""
        if not query or len(query) < 1:
            return []
        
        query_upper = query.upper().strip()
        results = []
        exact_matches = []
        starts_with = []
        contains = []
        
        for inst in self.instruments:
            # Get searchable fields
            name = (inst.get('name') or '').upper()
            trading_symbol = (inst.get('trading_symbol') or '').upper()
            asset_symbol = (inst.get('asset_symbol') or '').upper()
            inst_segment = inst.get('segment', '')
            
            # Filter by segment if specified
            if segment:
                seg_upper = segment.upper()
                if seg_upper not in inst_segment.upper() and seg_upper not in inst.get('exchange', '').upper():
                    continue
            
            # Check for matches
            matched = False
            match_type = None
            
            # Exact match
            if name == query_upper or trading_symbol == query_upper or asset_symbol == query_upper:
                match_type = 'exact'
                matched = True
            # Starts with
            elif name.startswith(query_upper) or trading_symbol.startswith(query_upper) or asset_symbol.startswith(query_upper):
                match_type = 'starts'
                matched = True
            # Contains
            elif query_upper in name or query_upper in trading_symbol or query_upper in asset_symbol:
                match_type = 'contains'
                matched = True
            
            if matched:
                # For derivatives (F&O), use trading_symbol as display name
                # since name is same for all strikes/expiries
                segment_val = inst.get('segment', '')
                trading_sym = inst.get('trading_symbol', '')
                name_val = inst.get('name', '')
                
                # Determine display name: use trading_symbol for derivatives
                if '_FO' in segment_val or '_CD' in segment_val or inst.get('instrument_type') in ('CE', 'PE', 'FUT'):
                    display_name = trading_sym or name_val
                else:
                    display_name = name_val or trading_sym
                
                result = {
                    'name': name_val,
                    'display_name': display_name,  # What to show in UI
                    'trading_symbol': trading_sym,
                    'instrument_key': inst.get('instrument_key'),
                    'exchange': inst.get('exchange'),
                    'segment': segment_val,
                    'instrument_type': inst.get('instrument_type'),
                    'lot_size': inst.get('lot_size', 1),
                    'tick_size': inst.get('tick_size'),
                    'asset_symbol': inst.get('asset_symbol'),
                    'strike_price': inst.get('strike_price'),
                    'expiry': inst.get('expiry'),
                }
                
                if match_type == 'exact':
                    exact_matches.append(result)
                elif match_type == 'starts':
                    starts_with.append(result)
                else:
                    contains.append(result)
                
                # Early exit if we have enough results
                if len(exact_matches) + len(starts_with) + len(contains) >= limit * 3:
                    break
        
        # Combine results with priority: exact > starts_with > contains
        results = exact_matches + starts_with + contains
        
        # For equities, prioritize EQ segment over derivatives
        def sort_priority(item):
            seg = item.get('segment', '')
            inst_type = item.get('instrument_type', '')
            # Equity first, then Index, then others
            if '_EQ' in seg or inst_type == 'EQ':
                return 0
            elif 'INDEX' in seg:
                return 1
            elif '_FO' in seg:
                return 2
            return 3
        
        results.sort(key=sort_priority)
        
        return results[:limit]

# Global instrument master - loads from shares.json
instrument_master = InstrumentMaster()

@app.route('/api/search')
def symbol_search():
    """Search instruments from shares.json"""
    query = request.args.get('q', '')
    segment = request.args.get('segment', '')
    
    if len(query) < 1:
        return jsonify([])
    
    try:
        results = instrument_master.search(query, segment, limit=50)
        logger.info(f"Search '{query}' returned {len(results)} results")
        return jsonify(results)
    except Exception as e:
        logger.error(f"Search error: {e}")
        return jsonify([])


# Strategy configuration endpoint
@app.route('/api/strategies')
def get_strategies():
    """Get available trading strategies"""
    return jsonify({
        'RSI_CROSS_30': {
            'name': 'RSI Cross 30',
            'description': 'Buy when RSI crosses above 30',
            'type': 'BUY',
            'enabled': config.STRATEGIES_ENABLED.get('rsi_cross_30', True),
        },
        'RSI_CROSS_70': {
            'name': 'RSI Cross 70',
            'description': 'Sell when RSI crosses below 70',
            'type': 'SELL',
            'enabled': config.STRATEGIES_ENABLED.get('rsi_cross_70', True),
        },
        'EMA_CROSSOVER_BUY': {
            'name': 'EMA Crossover (Buy)',
            'description': 'Buy when EMA9 crosses above EMA21',
            'type': 'BUY',
            'enabled': config.STRATEGIES_ENABLED.get('ema_crossover', False),
        },
        'EMA_CROSSOVER_SELL': {
            'name': 'EMA Crossover (Sell)',
            'description': 'Sell when EMA9 crosses below EMA21',
            'type': 'SELL',
            'enabled': config.STRATEGIES_ENABLED.get('ema_crossover', False),
        },
        'RANGE_BREAKOUT': {
            'name': 'Range Breakout',
            'description': 'Buy on breakout, sell on stop/target/trailing',
            'type': 'BOTH',
            'enabled': config.STRATEGIES_ENABLED.get('range_breakout', False),
        },
    })

@app.route('/api/strategies', methods=['POST'])
def update_strategy():
    """Toggle strategy on/off"""
    try:
        data = request.json
        logger.info(f"Update strategy request: {data}")
        
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        strategy = data.get('strategy')
        enabled = data.get('enabled', False)
        
        # Map strategy to config key
        key_map = {
            'RSI_CROSS_30': 'rsi_cross_30',
            'RSI_CROSS_70': 'rsi_cross_70',
            'EMA_CROSSOVER_BUY': 'ema_crossover',
            'EMA_CROSSOVER_SELL': 'ema_crossover',
            'RANGE_BREAKOUT': 'range_breakout',
        }
        
        if strategy in key_map:
            config.STRATEGIES_ENABLED[key_map[strategy]] = enabled
            logger.info(f"Strategy {strategy} set to {enabled}")
            return jsonify({'success': True, 'strategy': strategy, 'enabled': enabled})
        
        logger.warning(f"Unknown strategy: {strategy}")
        return jsonify({'success': False, 'error': f'Unknown strategy: {strategy}'}), 400
    except Exception as e:
        logger.error(f"Error updating strategy: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# Serve React app
@app.route('/')
def serve():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    if os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    return send_from_directory(app.static_folder, 'index.html')


# ==================== SOCKETIO EVENTS ====================
@socketio.on('connect')
def handle_connect():
    logger.info(f"Client connected: {request.sid}")
    emit('connected', {'status': 'ok'})

@socketio.on('disconnect')
def handle_disconnect():
    logger.info(f"Client disconnected: {request.sid}")

@socketio.on('subscribe')
def handle_subscribe(data):
    instruments = data.get('instruments', [])
    mode = data.get('mode', 'full')
    
    global market_stream
    if market_stream:
        market_stream.subscribe(instruments, mode)
        emit('subscribed', {'instruments': instruments})

@socketio.on('unsubscribe')
def handle_unsubscribe(data):
    instruments = data.get('instruments', [])
    
    global market_stream
    if market_stream:
        market_stream.unsubscribe(instruments)
        emit('unsubscribed', {'instruments': instruments})


# ==================== MAIN ====================
def main():
    print("""
    ╔═══════════════════════════════════════════════════════════════╗
    ║     UPSTOX PROFESSIONAL TRADING PLATFORM - API SERVER         ║
    ╠═══════════════════════════════════════════════════════════════╣
    ║                                                               ║
    ║  APIs Integrated:                                             ║
    ║  ├── User API (Profile, Funds, Margins)                       ║
    ║  ├── Portfolio API (Holdings, Positions)                      ║
    ║  ├── Order API (Place, Modify, Cancel, Multi, GTT)            ║
    ║  ├── History API (Historical & Intraday Candles)              ║
    ║  ├── Market Quote API (Quotes, LTP, OHLC)                     ║
    ║  ├── Options API (Chain, Contracts)                           ║
    ║  ├── Market Info API (Holidays, Timings, Status)              ║
    ║  ├── Charge API (Brokerage, Margins)                          ║
    ║  ├── P&L API (Summary, Details, Charges)                      ║
    ║  └── WebSocket API (Market Data, Portfolio Updates)           ║
    ║                                                               ║
    ║  Using LOCAL SDK from: sdk-reference/                         ║
    ║                                                               ║
    ╚═══════════════════════════════════════════════════════════════╝
    """)
    
    # Start OAuth callback server on port 5000 (separate from main app)
    def run_auth_server():
        """Run a minimal server on port 5000 just for OAuth callbacks"""
        from http.server import HTTPServer, BaseHTTPRequestHandler
        from urllib.parse import urlparse, parse_qs
        
        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                if parsed.path == '/callback':
                    params = parse_qs(parsed.query)
                    code = params.get('code', [None])[0]
                    error = params.get('error', [None])[0]
                    
                    if error:
                        self.send_response(400)
                        self.send_header('Content-type', 'text/html')
                        self.end_headers()
                        self.wfile.write(f"<h1>Error: {error}</h1>".encode())
                        return
                    
                    if code:
                        # Process the auth code
                        result = api.authenticate(auth_code=code)
                        if result.get('success'):
                            # Redirect to main app
                            self.send_response(302)
                            self.send_header('Location', f'http://127.0.0.1:{config.WEB_SERVER_PORT}/')
                            self.end_headers()
                            logger.info("✅ OAuth callback successful, redirecting to main app")
                            return
                        else:
                            self.send_response(400)
                            self.send_header('Content-type', 'text/html')
                            self.end_headers()
                            self.wfile.write(f"<h1>Auth failed: {result.get('error')}</h1>".encode())
                            return
                
                self.send_response(404)
                self.end_headers()
            
            def log_message(self, format, *args):
                logger.debug(f"Auth server: {args[0]}")
        
        try:
            auth_server = HTTPServer(('127.0.0.1', config.AUTH_SERVER_PORT), CallbackHandler)
            logger.info(f"🔐 OAuth callback server running on port {config.AUTH_SERVER_PORT}")
            auth_server.serve_forever()
        except Exception as e:
            logger.error(f"Auth server error: {e}")
    
    # Start auth server in background thread
    import threading
    auth_thread = threading.Thread(target=run_auth_server, daemon=True)
    auth_thread.start()
    
    # Try to authenticate with cached token
    result = api.authenticate()
    if not result.get('success'):
        print(f"\n🔐 Authentication URL: {result.get('auth_url')}")
        print("   Open URL in browser to login\n")
    
    # Test Telegram connection
    NotificationManager.test_connection()
    
    # Start watchlist scanner
    global watchlist_scanner
    watchlist_scanner = WatchlistScanner.get_instance()
    watchlist_scanner.start()
    
    logger.info(f"Starting main server on port {config.WEB_SERVER_PORT}...")
    socketio.run(app, host='0.0.0.0', port=config.WEB_SERVER_PORT, debug=True)


if __name__ == '__main__':
    main()
