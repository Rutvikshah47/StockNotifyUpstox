import React, { useState, useEffect } from 'react'
import { Search, Bell, User, LogOut, Menu, Wifi, WifiOff, Settings, X, Volume2, VolumeX, Moon, Sun, Trash2, ChevronDown } from 'lucide-react'
import { useAuthStore, useMarketStore, useUIStore } from '../store'
import api from '../utils/api'
import clsx from 'clsx'

const SEGMENTS = [
  { label: 'All', value: '' },
  { label: 'Index', value: 'INDEX' },
  { label: 'NSE Equity', value: 'NSE_EQ' },
  { label: 'BSE Equity', value: 'BSE_EQ' },
  { label: 'NSE F&O', value: 'NSE_FO' },
  { label: 'MCX', value: 'MCX' },
]

function Header({ user }) {
  const { streamStatus } = useMarketStore()
  const { toggleSidebar } = useUIStore()
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [showSearch, setShowSearch] = useState(false)
  const [selectedSegment, setSelectedSegment] = useState('')
  const [marketStatus, setMarketStatus] = useState(null)
  const [showNotifications, setShowNotifications] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [notifications, setNotifications] = useState([])
  const [settings, setSettings] = useState({
    soundEnabled: localStorage.getItem('soundEnabled') !== 'false',
    darkMode: true,
    telegramEnabled: localStorage.getItem('telegramEnabled') !== 'false',
  })
  const [showMobileSearch, setShowMobileSearch] = useState(false)

  useEffect(() => {
    fetchMarketStatus()
    fetchNotifications()
    const interval = setInterval(fetchMarketStatus, 60000)
    return () => clearInterval(interval)
  }, [])

  const fetchMarketStatus = async () => {
    try {
      const status = await api.getMarketStatus('NSE')
      setMarketStatus(status)
    } catch (err) {
      console.error('Failed to fetch market status:', err)
    }
  }

  const fetchNotifications = async () => {
    // Load notifications from localStorage or API
    const stored = localStorage.getItem('notifications')
    if (stored) {
      try {
        setNotifications(JSON.parse(stored))
      } catch (e) {
        setNotifications([])
      }
    }
  }

  const handleSearch = async (query, segment = selectedSegment) => {
    setSearchQuery(query)
    if (query.length < 2) {
      setSearchResults([])
      return
    }

    try {
      const results = await api.search(query, segment)
      setSearchResults(results)
    } catch (err) {
      console.error('Search failed:', err)
    }
  }

  const handleSegmentChange = (segment) => {
    setSelectedSegment(segment)
    if (searchQuery.length >= 2) {
      handleSearch(searchQuery, segment)
    }
  }

  const selectSymbol = (result) => {
    const displayName = result.display_name || result.trading_symbol || result.name
    useMarketStore.getState().setSelectedInstrument(result.instrument_key, displayName)
    setSearchQuery(displayName)
    setSearchResults([])
    setShowSearch(false)
    setShowMobileSearch(false)
    // Switch to chart panel to show the selected symbol
    useUIStore.getState().setActivePanel('chart')
  }

  const handleLogout = async () => {
    await api.logout()
    useAuthStore.getState().logout()
    window.location.reload()
  }

  const clearNotifications = () => {
    setNotifications([])
    localStorage.setItem('notifications', '[]')
  }

  const removeNotification = (idx) => {
    const updated = notifications.filter((_, i) => i !== idx)
    setNotifications(updated)
    localStorage.setItem('notifications', JSON.stringify(updated))
  }

  const updateSetting = (key, value) => {
    setSettings(prev => ({ ...prev, [key]: value }))
    localStorage.setItem(key, value.toString())
  }

  const unreadCount = notifications.filter(n => !n.read).length

  return (
    <header className="h-14 bg-trading-card border-b border-trading-border flex items-center justify-between px-2 sm:px-4">
      {/* Left Section */}
      <div className="flex items-center gap-2 sm:gap-4">
        <button onClick={toggleSidebar} className="p-2 hover:bg-trading-hover rounded-lg transition-colors">
          <Menu size={20} className="text-trading-muted" />
        </button>
        
        <div className="flex items-center gap-2 sm:gap-3">
          <div className="w-7 h-7 sm:w-8 sm:h-8 bg-gradient-to-br from-emerald-500 to-teal-600 rounded-lg flex items-center justify-center shadow-lg">
            <span className="text-white font-bold text-xs sm:text-sm">S</span>
          </div>
          <div className="hidden xs:flex flex-col">
            <span className="font-semibold text-base sm:text-lg tracking-tight leading-tight">StockNotify</span>
            <div className="hidden sm:flex items-center gap-1">
              <span className="w-1.5 h-1.5 bg-emerald-500 rounded-full"></span>
              <span className="text-[10px] text-emerald-400 leading-none">connected to upstox</span>
            </div>
          </div>
        </div>

        {/* Desktop Search */}
        <div className="relative ml-2 sm:ml-4 hidden md:block">
          <div className="flex items-center bg-trading-bg border border-trading-border rounded-lg">
            <Search size={16} className="text-trading-muted ml-3" />
            <input
              type="text"
              placeholder="Search symbols..."
              value={searchQuery}
              onChange={(e) => handleSearch(e.target.value)}
              onFocus={() => setShowSearch(true)}
              className="bg-transparent px-3 py-2 w-40 lg:w-64 text-sm focus:outline-none"
            />
            {/* Segment Dropdown */}
            <div className="relative">
              <select
                value={selectedSegment}
                onChange={(e) => handleSegmentChange(e.target.value)}
                className="bg-transparent text-xs text-trading-muted border-l border-trading-border px-2 py-2 pr-6 focus:outline-none cursor-pointer appearance-none"
              >
                {SEGMENTS.map(seg => (
                  <option key={seg.value} value={seg.value} className="bg-trading-card text-trading-text">
                    {seg.label}
                  </option>
                ))}
              </select>
              <ChevronDown size={12} className="absolute right-2 top-1/2 -translate-y-1/2 text-trading-muted pointer-events-none" />
            </div>
          </div>
          
          {/* Search Results */}
          {showSearch && searchResults.length > 0 && (
            <div className="absolute top-full left-0 mt-1 bg-trading-card border border-trading-border rounded-lg shadow-xl z-50 max-h-96 overflow-y-auto" style={{ minWidth: '400px' }}>
              {/* Segment Pills */}
              <div className="sticky top-0 bg-trading-card border-b border-trading-border p-2 flex flex-wrap gap-1">
                {SEGMENTS.map(seg => (
                  <button
                    key={seg.value}
                    onClick={() => handleSegmentChange(seg.value)}
                    className={clsx(
                      'px-2 py-0.5 text-xs rounded-full transition-colors',
                      selectedSegment === seg.value
                        ? 'bg-emerald-500 text-white'
                        : 'bg-trading-hover text-trading-muted hover:text-trading-text'
                    )}
                  >
                    {seg.label}
                  </button>
                ))}
              </div>
              
              {/* Results */}
              {searchResults.map((result, idx) => (
                <button
                  key={idx}
                  onClick={() => selectSymbol(result)}
                  className="w-full px-4 py-3 text-left hover:bg-trading-hover transition-colors flex items-center justify-between border-b border-trading-border/50 last:border-0 group"
                >
                  <div className="flex-1">
                    <div className="font-medium text-sm">{result.display_name || result.trading_symbol || result.name}</div>
                    <div className="text-xs text-trading-muted flex items-center gap-2">
                      <span className={clsx(
                        'inline-block px-1.5 py-0.5 rounded text-[10px]',
                        result.segment === 'INDEX' && 'bg-purple-500/20 text-purple-400',
                        result.segment === 'EQ' && 'bg-blue-500/20 text-blue-400',
                        result.segment === 'FO' && 'bg-orange-500/20 text-orange-400',
                        result.segment === 'CD' && 'bg-teal-500/20 text-teal-400',
                        !['INDEX', 'EQ', 'FO', 'CD'].includes(result.segment) && 'bg-trading-hover text-trading-muted'
                      )}>
                        {result.full_segment || `${result.exchange}_${result.segment}`}
                      </span>
                      {result.expiry && <span>Exp: {result.expiry}</span>}
                      {result.strike_price && <span>Strike: {result.strike_price}</span>}
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Center - Market Status */}
      {/* Center - Market Status (hidden on mobile) */}
      <div className="hidden sm:flex items-center gap-4 lg:gap-6">
        {marketStatus && (
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${marketStatus.status === 'open' ? 'bg-trading-green animate-pulse' : 'bg-trading-red'}`}></div>
            <span className="text-xs sm:text-sm text-trading-muted">
              {marketStatus.status === 'open' ? 'Open' : 'Closed'}
            </span>
          </div>
        )}
        
        <div className="hidden lg:flex items-center gap-2">
          {streamStatus === 'connected' ? (
            <Wifi size={16} className="text-trading-green" />
          ) : (
            <WifiOff size={16} className="text-trading-muted" />
          )}
          <span className="text-xs text-trading-muted capitalize">{streamStatus}</span>
        </div>
      </div>

      {/* Right Section */}
      <div className="flex items-center gap-1 sm:gap-3">
        {/* Mobile Search Button */}
        <button 
          onClick={() => setShowMobileSearch(true)}
          className="md:hidden p-2 hover:bg-trading-hover rounded-lg transition-colors"
        >
          <Search size={18} className="text-trading-muted" />
        </button>
        {/* Notifications */}
        <div className="relative">
          <button 
            onClick={() => { setShowNotifications(!showNotifications); setShowSettings(false); }}
            className="p-2 hover:bg-trading-hover rounded-lg transition-colors relative"
          >
            <Bell size={18} className="text-trading-muted" />
            {unreadCount > 0 && (
              <span className="absolute top-1 right-1 w-4 h-4 bg-trading-red rounded-full text-[10px] flex items-center justify-center text-white font-medium">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </button>

          {/* Notifications Dropdown */}
          {showNotifications && (
            <div className="absolute top-full right-0 mt-2 w-80 bg-trading-card border border-trading-border rounded-lg shadow-xl z-50">
              <div className="flex items-center justify-between p-3 border-b border-trading-border">
                <span className="font-medium">Notifications</span>
                {notifications.length > 0 && (
                  <button 
                    onClick={clearNotifications}
                    className="text-xs text-trading-muted hover:text-trading-red flex items-center gap-1"
                  >
                    <Trash2 size={12} /> Clear All
                  </button>
                )}
              </div>
              <div className="max-h-80 overflow-y-auto">
                {notifications.length === 0 ? (
                  <div className="p-8 text-center text-trading-muted">
                    <Bell size={32} className="mx-auto mb-2 opacity-30" />
                    <p className="text-sm">No notifications yet</p>
                    <p className="text-xs mt-1">Trading signals will appear here</p>
                  </div>
                ) : (
                  notifications.map((notif, idx) => (
                    <div key={idx} className="p-3 border-b border-trading-border/50 hover:bg-trading-hover/30 group">
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className={`text-xs font-medium ${notif.type === 'BUY' ? 'text-trading-green' : 'text-trading-red'}`}>
                            {notif.type} Signal
                          </div>
                          <div className="text-sm mt-0.5">{notif.message}</div>
                          <div className="text-xs text-trading-muted mt-1">{notif.time}</div>
                        </div>
                        <button 
                          onClick={() => removeNotification(idx)}
                          className="opacity-0 group-hover:opacity-100 p-1 hover:bg-trading-hover rounded"
                        >
                          <X size={12} className="text-trading-muted" />
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
        
        {/* Settings */}
        <div className="relative">
          <button 
            onClick={() => { setShowSettings(!showSettings); setShowNotifications(false); }}
            className="p-2 hover:bg-trading-hover rounded-lg transition-colors"
          >
            <Settings size={18} className="text-trading-muted" />
          </button>

          {/* Settings Dropdown */}
          {showSettings && (
            <div className="absolute top-full right-0 mt-2 w-64 bg-trading-card border border-trading-border rounded-lg shadow-xl z-50">
              <div className="p-3 border-b border-trading-border">
                <span className="font-medium">Settings</span>
              </div>
              <div className="p-2">
                {/* Sound Toggle */}
                <div className="flex items-center justify-between p-2 hover:bg-trading-hover rounded-lg">
                  <div className="flex items-center gap-2">
                    {settings.soundEnabled ? <Volume2 size={16} /> : <VolumeX size={16} />}
                    <span className="text-sm">Sound Alerts</span>
                  </div>
                  <button
                    onClick={() => updateSetting('soundEnabled', !settings.soundEnabled)}
                    className={`w-10 h-5 rounded-full transition-colors ${settings.soundEnabled ? 'bg-emerald-500' : 'bg-trading-border'}`}
                  >
                    <div className={`w-4 h-4 bg-white rounded-full transition-transform ml-0.5 ${settings.soundEnabled ? 'translate-x-5' : ''}`}></div>
                  </button>
                </div>

                {/* Telegram Toggle */}
                <div className="flex items-center justify-between p-2 hover:bg-trading-hover rounded-lg">
                  <div className="flex items-center gap-2">
                    <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
                      <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm4.64 6.8c-.15 1.58-.8 5.42-1.13 7.19-.14.75-.42 1-.68 1.03-.58.05-1.02-.38-1.58-.75-.88-.58-1.38-.94-2.23-1.5-.99-.65-.35-1.01.22-1.59.15-.15 2.71-2.48 2.76-2.69a.2.2 0 00-.05-.18c-.06-.05-.14-.03-.21-.02-.09.02-1.49.95-4.22 2.79-.4.27-.76.41-1.08.4-.36-.01-1.04-.2-1.55-.37-.63-.2-1.12-.31-1.08-.66.02-.18.27-.36.74-.55 2.92-1.27 4.86-2.11 5.83-2.51 2.78-1.16 3.35-1.36 3.73-1.36.08 0 .27.02.39.12.1.08.13.19.14.27-.01.06.01.24 0 .38z"/>
                    </svg>
                    <span className="text-sm">Telegram Alerts</span>
                  </div>
                  <button
                    onClick={() => updateSetting('telegramEnabled', !settings.telegramEnabled)}
                    className={`w-10 h-5 rounded-full transition-colors ${settings.telegramEnabled ? 'bg-emerald-500' : 'bg-trading-border'}`}
                  >
                    <div className={`w-4 h-4 bg-white rounded-full transition-transform ml-0.5 ${settings.telegramEnabled ? 'translate-x-5' : ''}`}></div>
                  </button>
                </div>

                {/* Dark Mode (always on) */}
                <div className="flex items-center justify-between p-2 hover:bg-trading-hover rounded-lg opacity-50">
                  <div className="flex items-center gap-2">
                    <Moon size={16} />
                    <span className="text-sm">Dark Mode</span>
                  </div>
                  <button disabled className="w-10 h-5 rounded-full bg-emerald-500">
                    <div className="w-4 h-4 bg-white rounded-full translate-x-5 ml-0.5"></div>
                  </button>
                </div>
              </div>
              <div className="p-3 border-t border-trading-border">
                <div className="text-xs text-trading-muted">
                  Version 1.0.0 • StockNotify
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="h-6 w-px bg-trading-border mx-2"></div>

        <div className="flex items-center gap-3">
          <div className="hidden sm:block text-right">
            <div className="text-sm font-medium">{user?.user_name || 'User'}</div>
            <div className="text-xs text-trading-muted">{user?.user_id}</div>
          </div>
          <div className="w-8 h-8 bg-trading-hover rounded-full flex items-center justify-center">
            <User size={16} className="text-trading-muted" />
          </div>
          <button 
            onClick={handleLogout}
            className="hidden sm:block p-2 hover:bg-trading-red/20 rounded-lg transition-colors"
            title="Logout"
          >
            <LogOut size={16} className="text-trading-red" />
          </button>
        </div>
      </div>

      {/* Click outside to close dropdowns */}
      {(showSearch || showNotifications || showSettings) && (
        <div 
          className="fixed inset-0 z-40" 
          onClick={() => { setShowSearch(false); setShowNotifications(false); setShowSettings(false); }}
        />
      )}

      {/* Mobile Search Modal */}
      {showMobileSearch && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-black/60" onClick={() => setShowMobileSearch(false)} />
          <div className="absolute top-0 left-0 right-0 bg-trading-card p-4 shadow-xl">
            <div className="flex items-center gap-2 mb-3">
              <Search size={18} className="text-trading-muted" />
              <input
                type="text"
                placeholder="Search symbols..."
                value={searchQuery}
                onChange={(e) => handleSearch(e.target.value)}
                className="flex-1 bg-trading-bg border border-trading-border rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-trading-blue"
                autoFocus
              />
              <button 
                onClick={() => { setShowMobileSearch(false); setSearchQuery(''); setSearchResults([]); }}
                className="p-2 hover:bg-trading-hover rounded-lg"
              >
                <X size={18} className="text-trading-muted" />
              </button>
            </div>
            
            {/* Segment Pills */}
            <div className="flex flex-wrap gap-1 mb-3">
              {SEGMENTS.map(seg => (
                <button
                  key={seg.value}
                  onClick={() => handleSegmentChange(seg.value)}
                  className={clsx(
                    'px-2 py-1 text-xs rounded-full transition-colors',
                    selectedSegment === seg.value
                      ? 'bg-emerald-500 text-white'
                      : 'bg-trading-hover text-trading-muted'
                  )}
                >
                  {seg.label}
                </button>
              ))}
            </div>
            
            {/* Mobile Search Results */}
            {searchResults.length > 0 && (
              <div className="max-h-[60vh] overflow-y-auto border-t border-trading-border pt-2">
                {searchResults.map((result, idx) => (
                  <button
                    key={idx}
                    onClick={() => { selectSymbol(result); setShowMobileSearch(false); }}
                    className="w-full px-3 py-3 text-left hover:bg-trading-hover transition-colors flex items-center justify-between border-b border-trading-border/50"
                  >
                    <div>
                      <div className="font-medium text-sm">{result.display_name || result.trading_symbol || result.name}</div>
                      <div className="text-xs text-trading-muted">{result.segment} • {result.exchange}</div>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  )
}

export default Header
