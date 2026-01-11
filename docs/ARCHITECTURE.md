# StockNotify Trading Platform - System Architecture

## Table of Contents
1. [High-Level Design (HLD)](#high-level-design-hld)
2. [Low-Level Design (LLD)](#low-level-design-lld)
3. [Data Flow Diagrams](#data-flow-diagrams)
4. [Database Schema](#database-schema)
5. [API Reference](#api-reference)

---

# High-Level Design (HLD)

## 1. System Overview

StockNotify is a comprehensive trading platform that provides:
- Real-time market data visualization
- Technical analysis with indicators (RSI, EMA)
- Automated trading signal generation
- Multi-channel notifications (Telegram)
- Portfolio and order management

## 2. Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENT LAYER                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     React Frontend (SPA)                             │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────────┐   │   │
│  │  │ Charts  │ │Watchlist│ │ Orders  │ │Portfolio│ │  Signals    │   │   │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └──────┬──────┘   │   │
│  │       │           │           │           │              │          │   │
│  │  ┌────┴───────────┴───────────┴───────────┴──────────────┴────┐    │   │
│  │  │              Zustand State Management                       │    │   │
│  │  └────────────────────────────┬───────────────────────────────┘    │   │
│  │                               │                                     │   │
│  │  ┌────────────────────────────┴───────────────────────────────┐    │   │
│  │  │         Socket.IO Client          │    REST API Client      │    │   │
│  │  └────────────────────────────────────────────────────────────┘    │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                    HTTP (8080) / WebSocket
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           APPLICATION LAYER                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                    Flask-SocketIO Server (Port 8080)                   │ │
│  │                                                                        │ │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────────┐ │ │
│  │  │ REST API     │  │ Socket.IO    │  │ Static File Server           │ │ │
│  │  │ Endpoints    │  │ Events       │  │ (React Build)                │ │ │
│  │  └──────┬───────┘  └──────┬───────┘  └──────────────────────────────┘ │ │
│  │         │                 │                                            │ │
│  │  ┌──────┴─────────────────┴──────────────────────────────────────────┐│ │
│  │  │                    Business Logic Layer                            ││ │
│  │  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────────┐  ││ │
│  │  │  │UpstoxAPI   │ │StrategyMgr │ │ Indicators │ │NotificationMgr │  ││ │
│  │  │  └────────────┘ └────────────┘ └────────────┘ └────────────────┘  ││ │
│  │  └───────────────────────────────────────────────────────────────────┘│ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│  ┌──────────────────┐  ┌──────────────────────────────────────────────────┐│
│  │ Auth Server      │  │              Background Services                  ││
│  │ (Port 5000)      │  │  ┌─────────────────┐  ┌─────────────────────┐   ││
│  │ OAuth Callback   │  │  │WatchlistScanner │  │ MarketDataStream    │   ││
│  └──────────────────┘  │  │  (60s interval) │  │ (WebSocket to Upstox)│   ││
│                        │  └─────────────────┘  └─────────────────────┘   ││
│                        │  ┌─────────────────┐                             ││
│                        │  │PortfolioStream  │                             ││
│                        │  │(Order Updates)  │                             ││
│                        │  └─────────────────┘                             ││
│                        └──────────────────────────────────────────────────┘│
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              DATA LAYER                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌────────────────────┐  ┌────────────────────┐  ┌──────────────────────┐  │
│  │   SQLite Database  │  │  File Storage      │  │  In-Memory Cache     │  │
│  │   (trading.db)     │  │                    │  │                      │  │
│  │  ├── candles       │  │  ├── shares.json   │  │  ├── LRU Cache       │  │
│  │  ├── watchlist     │  │  ├── config.py     │  │  ├── Strategy State  │  │
│  │  └── settings      │  │  └── access_token  │  │  └── Session Data    │  │
│  └────────────────────┘  └────────────────────┘  └──────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          EXTERNAL SERVICES                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌────────────────────────────────┐  ┌────────────────────────────────────┐│
│  │         Upstox APIs            │  │         Telegram API               ││
│  │  ├── REST API (HTTPS)          │  │  ├── Bot API                       ││
│  │  │   ├── User API              │  │  └── Send Notifications            ││
│  │  │   ├── Portfolio API         │  └────────────────────────────────────┘│
│  │  │   ├── Order API             │                                        │
│  │  │   ├── History API (V3)      │                                        │
│  │  │   ├── Market Quote API      │                                        │
│  │  │   ├── Options API           │                                        │
│  │  │   └── Charge API            │                                        │
│  │  └── WebSocket API             │                                        │
│  │      ├── Market Data Stream    │                                        │
│  │      └── Portfolio Stream      │                                        │
│  └────────────────────────────────┘                                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## 3. Component Description

### 3.1 Frontend Components

| Component | Responsibility |
|-----------|----------------|
| **Chart.jsx** | TradingView Lightweight Charts, OHLC display, signals, indicators |
| **Watchlist.jsx** | Instrument list, live prices, add/remove symbols |
| **Orders.jsx** | Order book, trade history, GTT orders |
| **Portfolio.jsx** | Holdings, positions, P&L display |
| **Header.jsx** | Search, notifications, settings, user profile |
| **SignalsDashboard.jsx** | Recent signals from scanner |
| **MobileNav.jsx** | Bottom navigation for mobile |

### 3.2 Backend Services

| Service | Responsibility | Lifecycle |
|---------|----------------|-----------|
| **Flask-SocketIO** | HTTP/WS server, API endpoints | Always running |
| **Auth Server** | OAuth2 callback handling | Daemon thread |
| **WatchlistScanner** | Background signal detection | Daemon thread (60s) |
| **MarketDataStream** | Live price streaming | On-demand |
| **PortfolioStream** | Order/position updates | On-demand |

### 3.3 Data Storage

| Storage | Type | Purpose |
|---------|------|---------|
| **trading.db** | SQLite | Candles, watchlist, settings |
| **shares.json** | JSON | 152K instrument master |
| **access_token.json** | JSON | Cached OAuth token |
| **config.py** | Python | Application configuration |

---

# Low-Level Design (LLD)

## 1. Class Diagrams

### 1.1 Backend Classes

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           UpstoxAPI                                      │
├─────────────────────────────────────────────────────────────────────────┤
│ - access_token: str                                                      │
│ - configuration: Configuration                                           │
│ - api_client: ApiClient                                                  │
│ - _user_api: UserApi                                                     │
│ - _portfolio_api: PortfolioApi                                           │
│ - _order_api: OrderApi                                                   │
│ - _history_api: HistoryV3Api                                             │
│ - _market_quote_api: MarketQuoteApi                                      │
│ - _options_api: OptionsApi                                               │
│ - _charge_api: ChargeApi                                                 │
├─────────────────────────────────────────────────────────────────────────┤
│ + authenticate() -> dict                                                 │
│ + get_auth_url() -> str                                                  │
│ + exchange_code(code: str) -> dict                                       │
│ + get_profile() -> dict                                                  │
│ + get_funds(segment: str) -> dict                                        │
│ + get_holdings() -> list                                                 │
│ + get_positions() -> list                                                │
│ + get_orders() -> list                                                   │
│ + get_trades() -> list                                                   │
│ + get_historical_candles(instrument_key, interval, from_date, to_date)   │
│ + get_intraday_candles(instrument_key, interval)                         │
│ + get_quotes(instrument_keys: list) -> dict                              │
│ + get_ltp(instrument_keys: list) -> dict                                 │
│ + place_order(order_params: dict) -> dict                                │
│ + modify_order(order_id, params) -> dict                                 │
│ + cancel_order(order_id) -> dict                                         │
│ + get_option_chain(instrument_key, expiry) -> dict                       │
│ + get_brokerage(params) -> dict                                          │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ uses
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                           Database                                       │
├─────────────────────────────────────────────────────────────────────────┤
│ - db_path: str                                                           │
│ - lock: threading.Lock                                                   │
├─────────────────────────────────────────────────────────────────────────┤
│ + _init_db()                                                             │
│ + save_candles(instrument_key, interval, candles: list)                  │
│ + get_candles(instrument_key, interval, from_ts, to_ts) -> list          │
│ + add_to_watchlist(instrument_key, name, exchange)                       │
│ + remove_from_watchlist(instrument_key)                                  │
│ + get_watchlist() -> list                                                │
│ + get_watchlist_settings(instrument_key) -> dict                         │
│ + update_watchlist_settings(instrument_key, settings)                    │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                        WatchlistScanner                                  │
├─────────────────────────────────────────────────────────────────────────┤
│ - _instance: WatchlistScanner (singleton)                                │
│ - _running: bool                                                         │
│ - _thread: threading.Thread                                              │
│ - _recent_signals: list                                                  │
│ - _notified_signals: set                                                 │
├─────────────────────────────────────────────────────────────────────────┤
│ + get_instance() -> WatchlistScanner                                     │
│ + start()                                                                │
│ + stop()                                                                 │
│ + get_recent_signals() -> list                                           │
│ - _scan_loop()                                                           │
│ - _scan_instrument(instrument_key, settings) -> list                     │
│ - _should_notify(signal) -> bool                                         │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                        MarketDataStream                                  │
├─────────────────────────────────────────────────────────────────────────┤
│ - api: UpstoxAPI                                                         │
│ - streamer: MarketDataStreamerV3                                         │
│ - running: bool                                                          │
│ - subscribed_instruments: set                                            │
├─────────────────────────────────────────────────────────────────────────┤
│ + start(instruments: list)                                               │
│ + stop()                                                                 │
│ + subscribe(instruments: list, mode: str)                                │
│ + unsubscribe(instruments: list)                                         │
│ - _on_message(message)                                                   │
│ - _on_error(error)                                                       │
│ - _on_close()                                                            │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                       NotificationManager                                │
├─────────────────────────────────────────────────────────────────────────┤
│ + send_telegram(message: str) -> bool                                    │
│ + notify_signal(signal: dict, instrument_name: str)                      │
│ + test_connection() -> bool                                              │
│ - _format_signal_message(signal, instrument) -> str                      │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                        InstrumentMaster                                  │
├─────────────────────────────────────────────────────────────────────────┤
│ - _instance: InstrumentMaster (singleton)                                │
│ - instruments: list                                                      │
│ - loaded: bool                                                           │
├─────────────────────────────────────────────────────────────────────────┤
│ + get_instance() -> InstrumentMaster                                     │
│ + load()                                                                 │
│ + search(query: str, segment: str, limit: int) -> list                   │
│ + get_by_key(instrument_key: str) -> dict                                │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1.2 Frontend State (Zustand)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          useUserStore                                    │
├─────────────────────────────────────────────────────────────────────────┤
│ - isAuthenticated: boolean                                               │
│ - user: { name, email, broker_name, user_id }                           │
│ - funds: { available_margin, used_margin }                              │
├─────────────────────────────────────────────────────────────────────────┤
│ + setUser(user)                                                          │
│ + setFunds(funds)                                                        │
│ + setAuthenticated(status)                                               │
│ + logout()                                                               │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                         useMarketStore                                   │
├─────────────────────────────────────────────────────────────────────────┤
│ - selectedInstrument: string                                             │
│ - selectedInstrumentName: string                                         │
│ - selectedInterval: string                                               │
│ - candles: array                                                         │
│ - volume: array                                                          │
│ - rsi: array                                                             │
│ - signals: array                                                         │
│ - watchlist: array                                                       │
│ - liveData: { [instrumentKey]: { ltp, change, volume } }                │
├─────────────────────────────────────────────────────────────────────────┤
│ + setSelectedInstrument(key, name)                                       │
│ + setSelectedInterval(interval)                                          │
│ + setChartData({ candles, volume, rsi, signals })                       │
│ + setWatchlist(list)                                                     │
│ + updateLiveData(instrumentKey, data)                                    │
└─────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                           useUIStore                                     │
├─────────────────────────────────────────────────────────────────────────┤
│ - sidebarOpen: boolean                                                   │
│ - activePanel: string                                                    │
│ - orderPanelOpen: boolean                                                │
│ - notifications: array                                                   │
├─────────────────────────────────────────────────────────────────────────┤
│ + toggleSidebar()                                                        │
│ + setActivePanel(panel)                                                  │
│ + setOrderPanelOpen(open)                                                │
│ + addNotification(notification)                                          │
│ + clearNotifications()                                                   │
└─────────────────────────────────────────────────────────────────────────┘
```

## 2. Function Specifications

### 2.1 Signal Generation Pipeline

```python
def generate_signals(df: pd.DataFrame, interval: str, strategies: dict) -> pd.DataFrame:
    """
    Generates trading signals based on enabled strategies.
    
    Input:
        df: DataFrame with columns [time, open, high, low, close, volume, rsi]
        interval: Timeframe string ('1minute', '5minute', 'day', etc.)
        strategies: Dict of enabled strategies {'rsi_cross_30': True, ...}
    
    Process:
        1. Add previous candle data (prev_close, prev_high, prev_rsi)
        2. Initialize position state for each strategy
        3. For each row:
           a. Check RSI_CROSS_30 conditions → BUY/SELL
           b. Check RSI_CROSS_70 conditions → SELL
           c. Check RANGE_BREAKOUT trend change → BUY/SELL
           d. Check EMA_CROSSOVER conditions → BUY/SELL
        4. Ensure alternating BUY/SELL per strategy
    
    Output:
        DataFrame with added columns [signal_type, signal_strategy, signal_price]
    """

def calculate_rsi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """
    Calculates RSI using Wilder's smoothing method.
    
    Formula:
        delta = close.diff()
        gain = delta.where(delta > 0, 0)
        loss = (-delta).where(delta < 0, 0)
        avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
        rs = avg_gain / (avg_loss + epsilon)
        rsi = 100 - (100 / (1 + rs))
    """

def detect_trend(df: pd.DataFrame, idx: int, params: dict) -> str:
    """
    Detects market trend for Range Breakout strategy.
    
    Method:
        1. Calculate EMA slope over lookback period
        2. Analyze price action (higher-highs/higher-lows)
        3. Combine signals with thresholds
    
    Returns: 'UPTREND' | 'DOWNTREND' | 'NEUTRAL'
    """
```

### 2.2 Chart Data Pipeline

```python
def format_candles_for_chart(candles: list, signals: list, instrument_key: str) -> dict:
    """
    Formats raw candle data for TradingView Lightweight Charts.
    
    Input:
        candles: List of [timestamp, open, high, low, close, volume]
        signals: List of signal dicts from generate_signals
        instrument_key: For notification context
    
    Process:
        1. Convert to DataFrame
        2. Convert timestamps to Unix (seconds)
        3. Filter market hours only
        4. Calculate RSI
        5. Generate signals
        6. Sort by time (ascending) - CRITICAL for Lightweight Charts
        7. Remove duplicates
        8. Format for JSON response
    
    Output:
        {
            'candles': [{ time, open, high, low, close }, ...],
            'volume': [{ time, value, color }, ...],
            'rsi': [{ time, value }, ...],
            'signals': [{ time, type, strategy, price, label }, ...]
        }
    """
```

---

# Data Flow Diagrams

## 1. Authentication Flow

```
┌────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
│  User  │     │  Frontend  │     │  Backend   │     │  Upstox    │
└───┬────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
    │                │                  │                  │
    │ 1. Click Login │                  │                  │
    │───────────────>│                  │                  │
    │                │ 2. GET /login    │                  │
    │                │─────────────────>│                  │
    │                │                  │ 3. Get Auth URL  │
    │                │                  │─────────────────>│
    │                │                  │<─────────────────│
    │                │ 4. Redirect      │                  │
    │                │<─────────────────│                  │
    │ 5. Redirect to Upstox            │                  │
    │<───────────────│                  │                  │
    │                │                  │                  │
    │ 6. User logs in at Upstox        │                  │
    │─────────────────────────────────────────────────────>│
    │                │                  │                  │
    │ 7. Redirect with code            │                  │
    │<─────────────────────────────────────────────────────│
    │                │                  │                  │
    │ 8. Callback to Auth Server (5000)│                  │
    │─────────────────────────────────>│                  │
    │                │                  │ 9. Exchange Code │
    │                │                  │─────────────────>│
    │                │                  │ 10. Access Token │
    │                │                  │<─────────────────│
    │                │                  │                  │
    │                │ 11. Save Token   │                  │
    │                │                  │                  │
    │ 12. Redirect to App              │                  │
    │<─────────────────────────────────│                  │
    │                │                  │                  │
    │ 13. App Loads  │                  │                  │
    │───────────────>│ 14. Check Auth  │                  │
    │                │─────────────────>│                  │
    │                │ 15. Authenticated│                  │
    │                │<─────────────────│                  │
    │                │                  │                  │
```

## 2. Chart Data Loading Flow

```
┌────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
│  User  │     │  Chart.jsx │     │  Backend   │     │  Database  │     │  Upstox    │
└───┬────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
    │                │                  │                  │                  │
    │ 1. Select NIFTY 50               │                  │                  │
    │───────────────>│                  │                  │                  │
    │                │ 2. GET /api/chart-data              │                  │
    │                │  ?instrument=NSE_INDEX|Nifty 50     │                  │
    │                │  &interval=5minute                  │                  │
    │                │─────────────────>│                  │                  │
    │                │                  │                  │                  │
    │                │                  │ 3. Check Cache   │                  │
    │                │                  │─────────────────>│                  │
    │                │                  │ 4. Cache Miss    │                  │
    │                │                  │<─────────────────│                  │
    │                │                  │                  │                  │
    │                │                  │ 5. Fetch Historical Data            │
    │                │                  │────────────────────────────────────>│
    │                │                  │ 6. Raw Candles                      │
    │                │                  │<────────────────────────────────────│
    │                │                  │                  │                  │
    │                │                  │ 7. Save to DB    │                  │
    │                │                  │─────────────────>│                  │
    │                │                  │                  │                  │
    │                │                  │──────────────────────────────────┐  │
    │                │                  │ 8. Process:                      │  │
    │                │                  │    - Filter market hours         │  │
    │                │                  │    - Calculate RSI               │  │
    │                │                  │    - Generate Signals            │  │
    │                │                  │    - Sort ascending              │  │
    │                │                  │<─────────────────────────────────┘  │
    │                │                  │                  │                  │
    │                │ 9. JSON Response │                  │                  │
    │                │  { candles, volume, rsi, signals }  │                  │
    │                │<─────────────────│                  │                  │
    │                │                  │                  │                  │
    │                │──────────────────────────────────────────────────────┐ │
    │                │ 10. Render:                                          │ │
    │                │     - Candlestick series                             │ │
    │                │     - Volume histogram                               │ │
    │                │     - RSI line + 70/30 levels                        │ │
    │                │     - Signal markers (B/S)                           │ │
    │                │<─────────────────────────────────────────────────────┘ │
    │                │                  │                  │                  │
    │ 11. Chart Displayed              │                  │                  │
    │<───────────────│                  │                  │                  │
```

## 3. Live Market Data Flow

```
┌────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
│  User  │     │  Frontend  │     │  Backend   │     │  Upstox WS │
└───┬────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
    │                │                  │                  │
    │ 1. Open App    │                  │                  │
    │───────────────>│                  │                  │
    │                │ 2. Socket.IO Connect                │
    │                │─────────────────>│                  │
    │                │                  │                  │
    │                │ 3. Subscribe(['NSE_INDEX|Nifty 50'])│
    │                │─────────────────>│                  │
    │                │                  │ 4. Start WS Stream│
    │                │                  │─────────────────>│
    │                │                  │                  │
    │                │                  │ 5. WS Connected  │
    │                │                  │<─────────────────│
    │                │                  │                  │
    │                │                  │    ┌─────────────┴───────────────┐
    │                │                  │    │ 6. Live Tick Data (every ms) │
    │                │                  │    │ { ltp, volume, bid, ask }    │
    │                │                  │    └─────────────┬───────────────┘
    │                │                  │<─────────────────│
    │                │                  │                  │
    │                │ 7. market_data event                │
    │                │ { instrument, ltp, change }         │
    │                │<─────────────────│                  │
    │                │                  │                  │
    │                │────────────────────────────────────────────────────┐
    │                │ 8. Update UI:                                      │
    │                │    - Watchlist prices                              │
    │                │    - Chart header                                  │
    │                │<───────────────────────────────────────────────────┘
    │                │                  │                  │
    │ 9. See Live Prices               │                  │
    │<───────────────│                  │                  │
```

## 4. Signal Notification Flow

```
┌────────────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
│WatchlistScanner│     │  Backend   │     │  Telegram  │     │   User     │
└───────┬────────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
        │                    │                  │                  │
        │ 1. Timer fires (60s)                  │                  │
        │────────────────────┐                  │                  │
        │                    │                  │                  │
        │ 2. For each watchlist item:           │                  │
        │    │                                  │                  │
        │    ├── Fetch latest candles           │                  │
        │    │   (via UpstoxAPI)                │                  │
        │    │                                  │                  │
        │    ├── Calculate indicators           │                  │
        │    │   (RSI, EMA)                     │                  │
        │    │                                  │                  │
        │    ├── Check enabled strategies       │                  │
        │    │   for this instrument            │                  │
        │    │                                  │                  │
        │    └── Generate signals               │                  │
        │                    │                  │                  │
        │<───────────────────┘                  │                  │
        │                    │                  │                  │
        │ 3. If new signal detected:            │                  │
        │────────────────────>                  │                  │
        │                    │                  │                  │
        │                    │ 4. Check settings│                  │
        │                    │    (notifications enabled?)         │
        │                    │                  │                  │
        │                    │ 5. Format message│                  │
        │                    │    📈 BUY Signal │                  │
        │                    │    NIFTY 50      │                  │
        │                    │    RSI Cross 30  │                  │
        │                    │    Price: 24500  │                  │
        │                    │─────────────────>│                  │
        │                    │                  │                  │
        │                    │                  │ 6. Send Message  │
        │                    │                  │─────────────────>│
        │                    │                  │                  │
        │                    │                  │ 7. Notification  │
        │                    │                  │       🔔         │
        │                    │                  │<─────────────────│
        │                    │                  │                  │
        │ 8. Store in recent_signals            │                  │
        │────────────────────>                  │                  │
        │                    │                  │                  │
```

## 5. Order Placement Flow

```
┌────────┐     ┌────────────┐     ┌────────────┐     ┌────────────┐
│  User  │     │OrderPanel  │     │  Backend   │     │  Upstox    │
└───┬────┘     └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
    │                │                  │                  │
    │ 1. Click Trade │                  │                  │
    │───────────────>│                  │                  │
    │                │ (Order Panel Opens)                 │
    │                │                  │                  │
    │ 2. Fill Order Details            │                  │
    │  - Symbol: NIFTY                 │                  │
    │  - Qty: 50                       │                  │
    │  - Type: LIMIT                   │                  │
    │  - Price: 24500                  │                  │
    │───────────────>│                  │                  │
    │                │                  │                  │
    │ 3. Submit      │                  │                  │
    │───────────────>│                  │                  │
    │                │ 4. POST /api/orders                 │
    │                │ { symbol, qty, type, price }        │
    │                │─────────────────>│                  │
    │                │                  │                  │
    │                │                  │ 5. Check READ_ONLY_MODE
    │                │                  │───────┐          │
    │                │                  │       │          │
    │                │                  │<──────┘          │
    │                │                  │                  │
    │                │                  │ (If READ_ONLY=False)
    │                │                  │ 6. Place Order   │
    │                │                  │─────────────────>│
    │                │                  │                  │
    │                │                  │ 7. Order Response│
    │                │                  │ { order_id, status }
    │                │                  │<─────────────────│
    │                │                  │                  │
    │                │ 8. Success       │                  │
    │                │<─────────────────│                  │
    │                │                  │                  │
    │ 9. Order Placed│                  │                  │
    │<───────────────│                  │                  │
    │                │                  │                  │
    │                │                  │    (Portfolio Stream)
    │                │                  │<─────────────────│
    │                │                  │ 10. Order Update │
    │                │ 11. portfolio_update                │
    │                │<─────────────────│                  │
    │ 12. Order Status Updated         │                  │
    │<───────────────│                  │                  │
```

## 6. Instrument Search Flow

```
┌────────┐     ┌────────────┐     ┌────────────┐     ┌─────────────────┐
│  User  │     │ Header.jsx │     │  Backend   │     │InstrumentMaster │
└───┬────┘     └─────┬──────┘     └─────┬──────┘     └────────┬────────┘
    │                │                  │                     │
    │ 1. Type "RELIANCE"               │                     │
    │───────────────>│                  │                     │
    │                │ 2. Debounce (300ms)                   │
    │                │───────────────┐  │                     │
    │                │               │  │                     │
    │                │<──────────────┘  │                     │
    │                │                  │                     │
    │                │ 3. GET /api/search?q=RELIANCE&segment=NSE_EQ
    │                │─────────────────>│                     │
    │                │                  │                     │
    │                │                  │ 4. Search in memory │
    │                │                  │────────────────────>│
    │                │                  │                     │
    │                │                  │    ┌────────────────┴────────────┐
    │                │                  │    │ 5. Filter 152K instruments: │
    │                │                  │    │    - Match segment          │
    │                │                  │    │    - Match query (fuzzy)    │
    │                │                  │    │    - Sort by relevance      │
    │                │                  │    │    - Limit 20 results       │
    │                │                  │    └────────────────┬────────────┘
    │                │                  │                     │
    │                │                  │ 6. Matched results  │
    │                │                  │<────────────────────│
    │                │                  │                     │
    │                │ 7. JSON Response │                     │
    │                │ [{ name, instrument_key, segment, expiry, strike }]
    │                │<─────────────────│                     │
    │                │                  │                     │
    │                │ 8. Show dropdown │                     │
    │<───────────────│                  │                     │
    │                │                  │                     │
    │ 9. Click "RELIANCE INDUSTRIES"   │                     │
    │───────────────>│                  │                     │
    │                │                  │                     │
    │                │ 10. setSelectedInstrument('NSE_EQ|INE002A01018', 'RELIANCE')
    │                │────────────────────────────────────────────────────────────>
    │                │                  │                     │
    │                │ 11. setActivePanel('chart')            │
    │                │                  │                     │
    │ 12. Chart loads for RELIANCE     │                     │
    │<───────────────│                  │                     │
```

---

# Database Schema

## SQLite Tables

```sql
-- Candle data storage
CREATE TABLE IF NOT EXISTS candles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_key TEXT NOT NULL,
    interval TEXT NOT NULL,
    timestamp INTEGER NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(instrument_key, interval, timestamp)
);

CREATE INDEX idx_candles_lookup 
ON candles(instrument_key, interval, timestamp);

-- Watchlist management
CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_key TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    exchange TEXT,
    segment TEXT,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Per-instrument notification settings
CREATE TABLE IF NOT EXISTS watchlist_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_key TEXT UNIQUE NOT NULL,
    notifications_enabled INTEGER DEFAULT 1,
    scan_interval INTEGER DEFAULT 60,
    strategies_enabled TEXT DEFAULT '{}',  -- JSON string
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (instrument_key) REFERENCES watchlist(instrument_key)
);
```

---

# API Reference

## REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/auth/status` | Check authentication status |
| GET | `/api/profile` | Get user profile |
| GET | `/api/funds` | Get available funds |
| GET | `/api/holdings` | Get portfolio holdings |
| GET | `/api/positions` | Get open positions |
| GET | `/api/orders` | Get order book |
| GET | `/api/trades` | Get trade history |
| GET | `/api/chart-data` | Get formatted chart data |
| GET | `/api/search` | Search instruments |
| GET | `/api/strategies` | Get strategy configs |
| POST | `/api/strategies` | Update strategy status |
| GET | `/api/watchlist` | Get watchlist |
| POST | `/api/watchlist` | Add to watchlist |
| DELETE | `/api/watchlist/:key` | Remove from watchlist |
| GET | `/api/watchlist/settings` | Get instrument settings |
| POST | `/api/watchlist/settings` | Update instrument settings |
| GET | `/api/signals/recent` | Get recent signals |
| POST | `/api/orders` | Place order |
| PUT | `/api/orders/:id` | Modify order |
| DELETE | `/api/orders/:id` | Cancel order |

## Socket.IO Events

| Event | Direction | Payload |
|-------|-----------|---------|
| `connect` | Client→Server | - |
| `subscribe` | Client→Server | `{ instruments: [], mode: 'full' }` |
| `unsubscribe` | Client→Server | `{ instruments: [] }` |
| `market_data` | Server→Client | `{ instrument, ltp, change, volume }` |
| `portfolio_update` | Server→Client | `{ type, data }` |
| `stream_status` | Server→Client | `{ status: 'connected'/'disconnected' }` |

---

## Resource Summary

| Metric | Value |
|--------|-------|
| **Total Lines of Code** | ~5,000 (Backend) + ~3,000 (Frontend) |
| **Database Tables** | 3 |
| **REST Endpoints** | 25+ |
| **Socket Events** | 6 |
| **Background Threads** | 4 |
| **External APIs** | 2 (Upstox, Telegram) |
| **Supported Intervals** | 8 |
| **Trading Strategies** | 4 |
