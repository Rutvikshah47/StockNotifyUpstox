# Upstox Professional Trading Platform

A comprehensive, full-featured trading platform built with **Python (Flask)** backend and **React** frontend, utilizing **ALL** Upstox APIs.

## Features

### 📊 Market Data
- Real-time WebSocket streaming (LTP, quotes, depth)
- Historical candle data (1m, 5m, 15m, 30m, 1H, 1D, 1W, 1M)
- TradingView-style interactive charts
- Technical indicators (RSI, EMA, MACD, Bollinger Bands, ATR)

### 📈 Portfolio Management
- Holdings view with P&L
- Positions tracking (intraday & delivery)
- Funds & margin overview
- Convert positions between products

### 🛒 Order Management
- Place market/limit/SL/SL-M orders
- Modify pending orders
- Cancel orders
- Multi-order placement
- GTT (Good Till Triggered) orders
- After Market Orders (AMO)

### 📋 Other Features
- Watchlist with real-time prices
- Symbol search with autocomplete
- Option chain viewer
- Market holidays & timings
- Brokerage calculator
- P&L reports
- Telegram notifications

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Python 3.10+, Flask, Flask-SocketIO |
| Frontend | React 18, Vite, TailwindCSS |
| Charts | TradingView Lightweight Charts |
| Database | SQLite |
| Real-time | WebSocket (Socket.IO) |
| SDK | Local Upstox SDK (`sdk-reference/`) |

## Project Structure

```
upstox-trading/
├── app.py                 # Main Flask backend
├── config.py              # Configuration
├── requirements.txt       # Python dependencies
├── start.sh              # Startup script
├── frontend/             # React frontend
│   ├── src/
│   │   ├── components/   # React components
│   │   ├── store/        # Zustand state management
│   │   └── utils/        # API client, formatters
│   └── package.json
├── sdk-reference/        # Local Upstox SDK
│   ├── upstox_client/    # SDK source
│   ├── docs/             # API documentation
│   └── examples/         # Usage examples
└── logs/                 # Application logs
```

## Quick Start

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ (for frontend development)
- Upstox Trading Account

### 2. Setup Upstox App
1. Go to [Upstox Developer Portal](https://account.upstox.com/developer/apps)
2. Create a new app:
   - **App Name**: TradingPlatform
   - **Redirect URI**: `http://127.0.0.1:5000/callback`
3. Copy **API Key** and **API Secret**

### 3. Configure
Edit `config.py`:
```python
API_KEY = "your_api_key"
API_SECRET = "your_api_secret"
```

### 4. Run

**Option A: Using startup script (recommended)**
```bash
chmod +x start.sh
./start.sh
```

**Option B: Manual**
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -e sdk-reference/

# Build frontend
cd frontend
npm install
npm run build
cd ..

# Start server
python app.py
```

### 5. Access
Open http://localhost:8080 in your browser

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/auth/status` | Check auth status |
| GET | `/api/auth/login` | Get login URL |
| GET | `/api/auth/callback` | OAuth callback |
| GET | `/api/auth/logout` | Logout |

### User
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/user/profile` | Get user profile |
| GET | `/api/user/funds` | Get funds & margin |

### Portfolio
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/portfolio/holdings` | Get holdings |
| GET | `/api/portfolio/positions` | Get positions |
| POST | `/api/portfolio/convert` | Convert position |

### Orders
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/orders` | Get order book |
| POST | `/api/orders` | Place order |
| PUT | `/api/orders/:id` | Modify order |
| DELETE | `/api/orders/:id` | Cancel order |
| GET | `/api/trades` | Get trades |

### GTT Orders
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/gtt` | Get GTT orders |
| POST | `/api/gtt` | Place GTT order |
| DELETE | `/api/gtt/:id` | Cancel GTT order |

### Market Data
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/market/quotes` | Full market quotes |
| GET | `/api/market/ltp` | Last traded price |
| GET | `/api/market/ohlc` | OHLC data |
| GET | `/api/market/candles/:key` | Historical candles |
| GET | `/api/market/intraday/:key` | Intraday candles |

### Options
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/options/chain/:key` | Option chain |
| GET | `/api/options/contracts/:key` | Option contracts |

### Market Info
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/market/status` | Market status |
| GET | `/api/market/holidays` | Holidays list |
| GET | `/api/market/timings` | Exchange timings |

### Watchlist
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/watchlist` | Get watchlist |
| POST | `/api/watchlist` | Add to watchlist |
| DELETE | `/api/watchlist/:key` | Remove from watchlist |

### WebSocket Events

**Client → Server**
```javascript
socket.emit('subscribe', { instruments: ['NSE_INDEX|Nifty 50'], mode: 'full' })
socket.emit('unsubscribe', { instruments: ['NSE_INDEX|Nifty 50'] })
```

**Server → Client**
```javascript
socket.on('market_data', (tick) => { /* real-time tick */ })
socket.on('portfolio_update', (update) => { /* order/position update */ })
socket.on('stream_status', (status) => { /* connected/disconnected */ })
```

## SDK Reference

The local SDK in `sdk-reference/` contains:
- Full API documentation (`docs/`)
- Example implementations (`examples/`)
- All Upstox API classes (`upstox_client/`)

Key APIs:
- `UserApi` - Profile, funds
- `PortfolioApi` - Holdings, positions
- `OrderApi` - Order management
- `OrderApiV3` - GTT orders
- `HistoryApi` - Historical data
- `MarketQuoteApi` - Quotes, LTP
- `OptionsApi` - Option chain
- `MarketHolidaysAndTimingsApi` - Market info
- `ChargeApi` - Brokerage calculation
- `TradeProfitAndLossApi` - P&L reports
- `MarketDataStreamerV3` - Real-time data
- `PortfolioDataStreamer` - Order updates

## Troubleshooting

### Common Issues

**1. Authentication Error**
- Verify API Key and Secret in `config.py`
- Ensure Redirect URI matches exactly: `http://127.0.0.1:5000/callback`

**2. No Market Data**
- Check if market is open
- Verify symbol format (e.g., `NSE_INDEX|Nifty 50`)

**3. WebSocket Not Connecting**
- Ensure token is valid (re-login if needed)
- Check firewall/proxy settings

**4. Frontend Not Loading**
- Build frontend: `cd frontend && npm run build`
- Check if `frontend/dist/` exists

## Development

### Frontend Development
```bash
cd frontend
npm install
npm run dev  # Starts dev server at http://localhost:3000
```

### Backend Development
```bash
source venv/bin/activate
python app.py
```

## License

MIT License - See LICENSE file

## Disclaimer

This software is for educational purposes only. Trading in financial markets involves risk. Use at your own risk.
