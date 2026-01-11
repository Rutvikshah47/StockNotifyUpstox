import React, { useEffect, useState } from 'react'
import { RefreshCw, Plus, X, Search, TrendingUp, TrendingDown, ExternalLink, Wifi, Bell, BellOff, Settings, ChevronDown } from 'lucide-react'
import { useWatchlistStore, useMarketStore, useUIStore } from '../store'
import api from '../utils/api'
import { formatNumber, formatPercent, getPriceClass, getSymbolName } from '../utils/format'
import clsx from 'clsx'
import socketService from '../services/socket'

const SEGMENTS = [
  { label: 'All', value: '' },
  { label: 'Index', value: 'INDEX' },
  { label: 'NSE Equity', value: 'NSE_EQ' },
  { label: 'BSE Equity', value: 'BSE_EQ' },
  { label: 'MCX F&O', value: 'MCX' },
  { label: 'Currency', value: 'CD' },
]

const INTERVALS = [
  { label: '1m', value: '1minute' },
  { label: '5m', value: '5minute' },
  { label: '15m', value: '15minute' },
  { label: '30m', value: '30minute' },
  { label: '1H', value: '1hour' },
]

const STRATEGIES = [
  { id: 'rsi_cross_30', name: 'RSI Cross 30', description: 'Buy when RSI crosses above 30' },
  { id: 'rsi_cross_70', name: 'RSI Cross 70', description: 'Sell when RSI drops below 70' },
  { id: 'range_breakout', name: 'Range Breakout', description: 'Buy on breakout, sell on reversal' },
  { id: 'ema_crossover', name: 'EMA Crossover', description: 'EMA 9/21 crossover signals' },
]

function Watchlist() {
  const { items, setItems, addItem, removeItem, updateItem } = useWatchlistStore()
  const { setSelectedInstrument, ltp, streamStatus } = useMarketStore()
  const { setActivePanel, setOrderPanelOpen } = useUIStore()
  
  const [loading, setLoading] = useState(false)
  const [showAddModal, setShowAddModal] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [searchLoading, setSearchLoading] = useState(false)
  const [selectedSegment, setSelectedSegment] = useState('')
  
  // Settings state
  const [settings, setSettings] = useState({})
  const [showSettingsModal, setShowSettingsModal] = useState(false)
  const [editingItem, setEditingItem] = useState(null)
  const [editSettings, setEditSettings] = useState({ notifications_enabled: true, strategies: [], interval: '5minute' })

  useEffect(() => {
    fetchWatchlist()
    fetchAllSettings()
    
    // Fallback: Refresh LTP every 10 seconds if WebSocket not connected
    const interval = setInterval(() => {
      if (streamStatus !== 'connected') {
        refreshLTP()
      }
    }, 10000)
    return () => clearInterval(interval)
  }, [streamStatus])

  // Subscribe to WebSocket for watchlist instruments
  useEffect(() => {
    if (items.length > 0 && streamStatus === 'connected') {
      const instruments = items.map(item => item.instrument_key)
      console.log('📡 Subscribing to watchlist instruments:', instruments)
      socketService.subscribe(instruments)
    }
  }, [items, streamStatus])

  const fetchAllSettings = async () => {
    try {
      const allSettings = await api.getWatchlistSettings()
      const settingsMap = {}
      allSettings.forEach(s => {
        settingsMap[s.instrument_key] = s
      })
      setSettings(settingsMap)
    } catch (err) {
      console.error('Failed to fetch watchlist settings:', err)
    }
  }

  const toggleNotifications = async (instrumentKey, currentEnabled) => {
    try {
      await api.updateWatchlistItemSettings(instrumentKey, { notifications_enabled: !currentEnabled })
      setSettings(prev => ({
        ...prev,
        [instrumentKey]: {
          ...prev[instrumentKey],
          notifications_enabled: !currentEnabled
        }
      }))
    } catch (err) {
      console.error('Failed to toggle notifications:', err)
    }
  }

  const openSettings = (item) => {
    setEditingItem(item)
    const itemSettings = settings[item.instrument_key] || { notifications_enabled: true, strategies: ['rsi_cross_30', 'range_breakout'], interval: '5minute' }
    setEditSettings(itemSettings)
    setShowSettingsModal(true)
  }

  const saveSettings = async () => {
    if (!editingItem) return
    try {
      await api.updateWatchlistItemSettings(editingItem.instrument_key, {
        notifications_enabled: editSettings.notifications_enabled,
        strategies: editSettings.strategies,
        interval: editSettings.interval
      })
      setSettings(prev => ({
        ...prev,
        [editingItem.instrument_key]: editSettings
      }))
      setShowSettingsModal(false)
      setEditingItem(null)
    } catch (err) {
      console.error('Failed to save settings:', err)
    }
  }

  const toggleStrategy = (strategyId) => {
    setEditSettings(prev => ({
      ...prev,
      strategies: prev.strategies.includes(strategyId)
        ? prev.strategies.filter(s => s !== strategyId)
        : [...prev.strategies, strategyId]
    }))
  }

  const fetchWatchlist = async () => {
    setLoading(true)
    try {
      const result = await api.getWatchlist()
      setItems(result)
    } catch (err) {
      console.error('Failed to fetch watchlist:', err)
    } finally {
      setLoading(false)
    }
  }

  const refreshLTP = async () => {
    if (items.length === 0) return
    
    try {
      const symbols = items.map(i => i.instrument_key)
      const ltpData = await api.getLTP(symbols)
      
      Object.entries(ltpData).forEach(([key, data]) => {
        updateItem(key, {
          ltp: data.last_price,
          change: data.change,
          change_percent: data.change_percent
        })
      })
    } catch (err) {
      console.error('Failed to refresh LTP:', err)
    }
  }

  const handleSearch = async (query, segment = selectedSegment) => {
    setSearchQuery(query)
    if (query.length < 1) {
      setSearchResults([])
      return
    }

    setSearchLoading(true)
    try {
      const results = await api.search(query, segment)
      setSearchResults(results)
    } catch (err) {
      console.error('Search failed:', err)
    } finally {
      setSearchLoading(false)
    }
  }
  
  const handleSegmentChange = (segment) => {
    setSelectedSegment(segment)
    if (searchQuery.length >= 1) {
      handleSearch(searchQuery, segment)
    }
  }

  const handleAddSymbol = async (result) => {
    try {
      // Add to watchlist
      await api.addToWatchlist({
        instrument_key: result.instrument_key,
        name: result.display_name || result.trading_symbol || result.name,
        exchange: result.exchange
      })
      addItem({
        instrument_key: result.instrument_key,
        name: result.display_name || result.trading_symbol || result.name,
        trading_symbol: result.trading_symbol,
        exchange: result.exchange,
        segment: result.segment,
        ltp: 0,
        change: 0,
        change_percent: 0
      })
      
      // Also select the symbol to show chart
      const displayName = result.display_name || result.trading_symbol || result.name
      setSelectedInstrument(result.instrument_key, displayName)
      setActivePanel('chart')
      
      setShowAddModal(false)
      setSearchQuery('')
      setSearchResults([])
      
      // Fetch LTP for new item
      refreshLTP()
    } catch (err) {
      console.error('Failed to add to watchlist:', err)
      // Still select the symbol even if watchlist add fails
      const displayName = result.display_name || result.trading_symbol || result.name
      setSelectedInstrument(result.instrument_key, displayName)
      setActivePanel('chart')
      setShowAddModal(false)
    }
  }

  const handleRemoveSymbol = async (instrumentKey) => {
    try {
      await api.removeFromWatchlist(instrumentKey)
      removeItem(instrumentKey)
    } catch (err) {
      console.error('Failed to remove from watchlist:', err)
    }
  }

  const handleSelectSymbol = (item) => {
    setSelectedInstrument(item.instrument_key, item.name || item.trading_symbol)
    setActivePanel('chart')
  }

  const handleTrade = (item) => {
    setSelectedInstrument(item.instrument_key, item.name || item.trading_symbol)
    setOrderPanelOpen(true)
  }

  return (
    <div className="flex-1 flex flex-col bg-trading-card">
      {/* Header */}
      <div className="h-12 border-b border-trading-border flex items-center justify-between px-4">
        <div className="flex items-center gap-2">
          <h2 className="font-medium">Watchlist</h2>
          <span className="text-sm text-trading-muted">({items.length})</span>
          {/* Connection indicator */}
          {streamStatus === 'connected' && (
            <span className="flex items-center gap-1 px-2 py-0.5 bg-blue-500/20 text-blue-400 text-xs rounded-full" title="WebSocket connected">
              <Wifi size={10} />
              Connected
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowAddModal(true)}
            className="flex items-center gap-1 px-3 py-1.5 bg-trading-blue text-white text-sm rounded-lg hover:bg-blue-600 transition-colors"
          >
            <Plus size={14} />
            Add
          </button>
          <button
            onClick={fetchWatchlist}
            className="p-2 hover:bg-trading-hover rounded-lg transition-colors"
          >
            <RefreshCw size={16} className={clsx('text-trading-muted', loading && 'animate-spin')} />
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto">
        {loading && items.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <div className="w-8 h-8 border-2 border-trading-blue border-t-transparent rounded-full animate-spin"></div>
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-trading-muted">
            <p className="mb-4">Your watchlist is empty</p>
            <button
              onClick={() => setShowAddModal(true)}
              className="btn-primary"
            >
              Add Symbols
            </button>
          </div>
        ) : (
          <div className="divide-y divide-trading-border/50">
            {items.map((item, idx) => {
              // Use real-time LTP from WebSocket if available, fallback to item data
              const livePrices = ltp[item.instrument_key]
              const currentLtp = livePrices?.ltp ?? item.ltp ?? 0
              const currentChange = livePrices?.change ?? item.change ?? 0
              const currentChangePercent = livePrices?.change_percent ?? item.change_percent ?? 0
              const isPositive = currentChange >= 0
              const isLive = livePrices && streamStatus === 'connected'
              
              return (
                <div
                  key={idx}
                  className="px-4 py-3 hover:bg-trading-hover/30 transition-colors group"
                >
                  <div className="flex items-center justify-between">
                    {/* Left - Symbol Info */}
                    <button
                      onClick={() => handleSelectSymbol(item)}
                      className="flex-1 text-left"
                    >
                      <div className="flex items-center gap-2">
                        <span className="font-medium">{item.name || getSymbolName(item.instrument_key)}</span>
                        <span className="text-xs text-trading-muted">{item.exchange}</span>
                        {isLive && <span className="w-1.5 h-1.5 bg-blue-500 rounded-full" title="Real-time updates"></span>}
                      </div>
                    </button>

                    {/* Center - Price */}
                    <div className="flex items-center gap-4">
                      <div className="text-right">
                        <div className={clsx('font-mono font-medium', isLive && 'text-white')}>
                          ₹{formatNumber(currentLtp)}
                        </div>
                        <div className={clsx(
                          'flex items-center justify-end gap-1 text-sm',
                          getPriceClass(currentChange)
                        )}>
                          {isPositive ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
                          <span>{formatPercent(currentChangePercent)}</span>
                        </div>
                      </div>

                      {/* Actions */}
                      <div className="flex items-center gap-1">
                        {/* Notification Toggle - Always Visible */}
                        <button
                          onClick={(e) => {
                            e.stopPropagation()
                            toggleNotifications(item.instrument_key, settings[item.instrument_key]?.notifications_enabled ?? true)
                          }}
                          className={clsx(
                            'p-1.5 rounded transition-colors',
                            settings[item.instrument_key]?.notifications_enabled !== false
                              ? 'text-emerald-400 hover:bg-emerald-500/20'
                              : 'text-trading-muted hover:bg-trading-hover'
                          )}
                          title={settings[item.instrument_key]?.notifications_enabled !== false ? 'Notifications ON' : 'Notifications OFF'}
                        >
                          {settings[item.instrument_key]?.notifications_enabled !== false ? <Bell size={14} /> : <BellOff size={14} />}
                        </button>
                        
                        {/* Settings Button */}
                        <button
                          onClick={(e) => {
                            e.stopPropagation()
                            openSettings(item)
                          }}
                          className="p-1.5 hover:bg-trading-hover rounded transition-colors text-trading-muted opacity-0 group-hover:opacity-100"
                          title="Signal Settings"
                        >
                          <Settings size={14} />
                        </button>
                        
                        {/* Trade Buttons */}
                        <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                          <button
                            onClick={() => handleTrade(item)}
                            className="px-2 py-1 text-xs font-medium bg-trading-green/20 text-trading-green rounded hover:bg-trading-green/30 transition-colors"
                          >
                            B
                          </button>
                          <button
                            onClick={() => handleTrade(item)}
                            className="px-2 py-1 text-xs font-medium bg-trading-red/20 text-trading-red rounded hover:bg-trading-red/30 transition-colors"
                          >
                            S
                          </button>
                          <button
                            onClick={() => handleSelectSymbol(item)}
                            className="p-1.5 hover:bg-trading-hover rounded transition-colors"
                          >
                            <ExternalLink size={12} className="text-trading-muted" />
                          </button>
                          <button
                            onClick={() => handleRemoveSymbol(item.instrument_key)}
                            className="p-1.5 hover:bg-trading-red/20 rounded transition-colors"
                          >
                            <X size={12} className="text-trading-red" />
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Add Symbol Modal */}
      {showAddModal && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
          <div className="card w-full max-w-md mx-4">
            <div className="flex items-center justify-between p-4 border-b border-trading-border">
              <h3 className="font-medium">Add to Watchlist</h3>
              <button
                onClick={() => {
                  setShowAddModal(false)
                  setSearchQuery('')
                  setSearchResults([])
                }}
                className="p-1 hover:bg-trading-hover rounded transition-colors"
              >
                <X size={18} className="text-trading-muted" />
              </button>
            </div>

            <div className="p-4">
              {/* Segment Filter */}
              <div className="flex flex-wrap gap-1 mb-3">
                {SEGMENTS.map(seg => (
                  <button
                    key={seg.value}
                    onClick={() => handleSegmentChange(seg.value)}
                    className={clsx(
                      'px-3 py-1 text-xs rounded-full transition-colors',
                      selectedSegment === seg.value
                        ? 'bg-trading-blue text-white'
                        : 'bg-trading-hover text-trading-muted hover:text-trading-text'
                    )}
                  >
                    {seg.label}
                  </button>
                ))}
              </div>
              
              <div className="relative">
                <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-trading-muted" />
                <input
                  type="text"
                  placeholder="Search symbols (e.g. NIFTY, RELIANCE, GOLD)..."
                  value={searchQuery}
                  onChange={(e) => handleSearch(e.target.value)}
                  className="input w-full pl-10"
                  autoFocus
                />
              </div>

              <div className="mt-4 max-h-72 overflow-y-auto">
                {searchLoading ? (
                  <div className="flex items-center justify-center py-8">
                    <div className="w-6 h-6 border-2 border-trading-blue border-t-transparent rounded-full animate-spin"></div>
                  </div>
                ) : searchResults.length === 0 && searchQuery.length >= 1 ? (
                  <p className="text-center text-trading-muted py-8">No results found</p>
                ) : (
                  <div className="space-y-1">
                    {searchResults.map((result, idx) => (
                      <button
                        key={idx}
                        onClick={() => handleAddSymbol(result)}
                        className="w-full p-3 text-left hover:bg-trading-hover rounded-lg transition-colors flex items-center justify-between group"
                      >
                        <div>
                          <div className="font-medium">{result.display_name || result.trading_symbol || result.name}</div>
                          <div className="text-xs text-trading-muted">
                            <span className={clsx(
                              'inline-block px-1.5 py-0.5 rounded mr-2',
                              result.segment === 'INDEX' && 'bg-purple-500/20 text-purple-400',
                              result.segment === 'EQ' && 'bg-blue-500/20 text-blue-400',
                              result.segment === 'FO' && 'bg-orange-500/20 text-orange-400',
                              result.segment === 'CD' && 'bg-teal-500/20 text-teal-400',
                            )}>
                              {result.full_segment || `${result.exchange}_${result.segment}`}
                            </span>
                          </div>
                        </div>
                        <Plus size={16} className="text-trading-blue opacity-0 group-hover:opacity-100 transition-opacity" />
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Settings Modal */}
      {showSettingsModal && editingItem && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50">
          <div className="card w-full max-w-md mx-4">
            <div className="flex items-center justify-between p-4 border-b border-trading-border">
              <div>
                <h3 className="font-medium">Signal Settings</h3>
                <p className="text-sm text-trading-muted">{editingItem.name || getSymbolName(editingItem.instrument_key)}</p>
              </div>
              <button
                onClick={() => {
                  setShowSettingsModal(false)
                  setEditingItem(null)
                }}
                className="p-1 hover:bg-trading-hover rounded transition-colors"
              >
                <X size={18} className="text-trading-muted" />
              </button>
            </div>

            <div className="p-4 space-y-4">
              {/* Notifications Toggle */}
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Notifications</p>
                  <p className="text-sm text-trading-muted">Send alerts when signals trigger</p>
                </div>
                <button
                  onClick={() => setEditSettings(prev => ({ ...prev, notifications_enabled: !prev.notifications_enabled }))}
                  className={clsx(
                    'w-12 h-6 rounded-full transition-colors relative',
                    editSettings.notifications_enabled ? 'bg-emerald-500' : 'bg-trading-hover'
                  )}
                >
                  <div className={clsx(
                    'w-5 h-5 bg-white rounded-full absolute top-0.5 transition-all',
                    editSettings.notifications_enabled ? 'right-0.5' : 'left-0.5'
                  )} />
                </button>
              </div>

              {/* Interval Selection */}
              <div>
                <p className="font-medium mb-2">Scan Interval</p>
                <div className="flex flex-wrap gap-2">
                  {INTERVALS.map(int => (
                    <button
                      key={int.value}
                      onClick={() => setEditSettings(prev => ({ ...prev, interval: int.value }))}
                      className={clsx(
                        'px-3 py-1.5 rounded-lg text-sm transition-colors',
                        editSettings.interval === int.value
                          ? 'bg-trading-blue text-white'
                          : 'bg-trading-hover text-trading-muted hover:text-white'
                      )}
                    >
                      {int.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Strategy Selection */}
              <div>
                <p className="font-medium mb-2">Active Strategies</p>
                <div className="space-y-2">
                  {STRATEGIES.map(strategy => (
                    <button
                      key={strategy.id}
                      onClick={() => toggleStrategy(strategy.id)}
                      className={clsx(
                        'w-full flex items-center justify-between p-3 rounded-lg border transition-colors text-left',
                        editSettings.strategies?.includes(strategy.id)
                          ? 'border-emerald-500 bg-emerald-500/10'
                          : 'border-trading-border bg-trading-hover/30 hover:border-trading-muted'
                      )}
                    >
                      <div>
                        <p className={clsx('font-medium', editSettings.strategies?.includes(strategy.id) && 'text-emerald-400')}>
                          {strategy.name}
                        </p>
                        <p className="text-xs text-trading-muted">{strategy.description}</p>
                      </div>
                      <div className={clsx(
                        'w-5 h-5 rounded border-2 flex items-center justify-center',
                        editSettings.strategies?.includes(strategy.id)
                          ? 'border-emerald-500 bg-emerald-500'
                          : 'border-trading-muted'
                      )}>
                        {editSettings.strategies?.includes(strategy.id) && (
                          <span className="text-white text-xs">✓</span>
                        )}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex gap-2 p-4 border-t border-trading-border">
              <button
                onClick={() => {
                  setShowSettingsModal(false)
                  setEditingItem(null)
                }}
                className="flex-1 px-4 py-2 bg-trading-hover text-trading-text rounded-lg hover:bg-trading-border transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={saveSettings}
                className="flex-1 px-4 py-2 bg-trading-blue text-white rounded-lg hover:bg-blue-600 transition-colors"
              >
                Save Settings
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default Watchlist
